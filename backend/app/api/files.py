from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from fastapi.concurrency import run_in_threadpool
from typing import List, Optional
from sqlalchemy.orm import Session
from app.schemas.schemas import FileItemResponse, KnowledgeBaseStatusResponse
from app.database.connection import get_db
from app.database.models import FileItem, DocumentChunk, DocumentKnowledgeBase
from app.services.ocr.ocr_engine import OCREngineService
from app.services.speech.speech_engine import SpeechEngineService
from app.services.crawler.web_scraper import WebScraperService
from app.services.rag.pipeline import RAGPipelineService
from datetime import datetime
import uuid
import os
import traceback

from app.api.auth import verify_clerk_token, get_or_create_db_user
from app.services.retention.cleanup import RetentionCleanupService
from app.services.knowledge_base.extractor import KnowledgeBaseService

router = APIRouter(prefix="/files", tags=["Files"])

@router.get("", response_model=List[FileItemResponse])
def list_files(
    project_id: Optional[str] = None,
    token_payload: dict = Depends(verify_clerk_token),
    db: Session = Depends(get_db)
):
    """Returns files owned strictly by the authenticated requesting user."""
    try:
        db_user = get_or_create_db_user(db, token_payload)
        if not db_user:
            return []
        query = db.query(FileItem).filter(
            FileItem.user_id == db_user.id,
            FileItem.cleanup_status == "active"
        )
        if project_id:
            query = query.filter(FileItem.project_id == project_id)
        db_files = query.order_by(FileItem.created_at.desc()).all()

        results = []
        for f in db_files:
            results.append(FileItemResponse(
                id=f.id,
                user_id=f.user_id,
                project_id=f.project_id,
                filename=f.filename,
                file_type=f.file_type,
                file_size_bytes=f.file_size_bytes,
                storage_url=f.storage_url,
                source_url=f.source_url,
                status=f.status,
                is_favorite=f.is_favorite,
                is_single_use=f.is_single_use,
                single_use_consumed=f.single_use_consumed,
                created_at=f.created_at
            ))
        return results
    except Exception as e:
        print(f"Database read warning: {e}")
        return []

@router.get("/{file_id}", response_model=FileItemResponse)
def get_file(
    file_id: str,
    token_payload: dict = Depends(verify_clerk_token),
    db: Session = Depends(get_db)
):
    """Fetches a specific file. Verifies requesting user is the authenticated owner."""
    db_user = get_or_create_db_user(db, token_payload)

    file_item = db.query(FileItem).filter(
        FileItem.id == file_id,
        FileItem.user_id == db_user.id,
        FileItem.cleanup_status == "active"
    ).first()

    if not file_item or file_item.single_use_consumed:
        raise HTTPException(status_code=404, detail="File not found, expired, or access denied.")

    return FileItemResponse(
        id=file_item.id,
        user_id=file_item.user_id,
        project_id=file_item.project_id,
        filename=file_item.filename,
        file_type=file_item.file_type,
        file_size_bytes=file_item.file_size_bytes,
        storage_url=file_item.storage_url,
        source_url=file_item.source_url,
        status=file_item.status,
        is_favorite=file_item.is_favorite,
        is_single_use=file_item.is_single_use,
        single_use_consumed=file_item.single_use_consumed,
        created_at=file_item.created_at
    )

@router.post("/upload", response_model=FileItemResponse, status_code=202)
async def upload_file(
    project_id: str = Form(...),
    file_type: str = Form(...), # 'pdf', 'image', 'video', 'audio', 'url', 'text'
    file: Optional[UploadFile] = File(None),
    source_url: Optional[str] = Form(None),
    text_content: Optional[str] = Form(None),
    is_single_use: bool = Form(False),
    token_payload: dict = Depends(verify_clerk_token),
    db: Session = Depends(get_db)
):
    """Validates file, saves to Supabase Storage, creates a queued record, and returns 202 immediately."""
    content_bytes = b""
    filename = "Pasted_Text.txt"
    content_type = "text/plain"
    if file:
        filename = file.filename or "document"
        content_type = file.content_type or "application/octet-stream"
        content_bytes = await file.read()
        size = len(content_bytes)
        if size > 50 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="File size exceeds maximum 50MB limit.")
    elif source_url:
        filename = source_url
        size = len(source_url.encode("utf-8"))
    elif text_content:
        size = len(text_content.encode("utf-8"))
    else:
        raise HTTPException(status_code=400, detail="Provide a file, source_url, or text_content.")

    file_id = f"file-{uuid.uuid4().hex[:6]}"

    def _save_and_enqueue() -> FileItemResponse:
        from datetime import timedelta
        from app.database.models import Project
        from app.services.storage.supabase_storage import SupabaseStorageService

        db_user = get_or_create_db_user(db, token_payload)
        storage_url = (
            SupabaseStorageService.save_file(file_id, filename, content_bytes, content_type)
            if file
            else f"/storage/{filename}"
        )

        project_exists = db.query(Project).filter(Project.id == project_id).first()
        if not project_exists:
            db.add(Project(
                id=project_id,
                user_id=db_user.id,
                name="Active Workspace",
                description="Auto-generated workspace context",
            ))
            db.commit()

        now = datetime.utcnow()
        expires = now + timedelta(days=15)
        initial_text = text_content if (text_content and not file and not source_url) else None

        db_file = FileItem(
            id=file_id,
            user_id=db_user.id,
            project_id=project_id,
            filename=filename,
            file_type=file_type,
            file_size_bytes=size,
            storage_url=storage_url,
            source_url=source_url,
            ocr_extracted_text=initial_text,
            status="queued",
            is_favorite=False,
            is_single_use=is_single_use,
            single_use_consumed=False,
            created_at=now,
            uploaded_at=now,
            expires_at=expires,
            cleanup_status="active",
        )
        db.add(db_file)
        db.commit()

        kb = KnowledgeBaseService.get_or_create_kb(db, db_file)
        kb.status = "queued"
        db.commit()

        KnowledgeBaseService.enqueue_extraction(file_id)

        return FileItemResponse(
            id=file_id,
            user_id=db_user.id,
            project_id=project_id,
            filename=filename,
            file_type=file_type,
            file_size_bytes=size,
            storage_url=storage_url,
            source_url=source_url,
            status="queued",
            is_favorite=False,
            is_single_use=is_single_use,
            single_use_consumed=False,
            created_at=now,
        )

    try:
        return await run_in_threadpool(_save_and_enqueue)
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"DATABASE WRITE FAILED during upload:\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Failed to queue file: {str(e)}")

@router.delete("/{file_id}")
def delete_file(
    file_id: str,
    token_payload: dict = Depends(verify_clerk_token),
    db: Session = Depends(get_db)
):
    """Deletes physical file, vector embeddings, chunks, and DB record for authenticated owner."""
    db_user = get_or_create_db_user(db, token_payload)

    res = RetentionCleanupService.delete_file_immediately(file_id, db_user.id, db)
    if res.get("status") in ["not_found", "unauthorized"]:
        raise HTTPException(status_code=404, detail="File not found, expired, or access denied.")

    return res

@router.post("/{file_id}/consume")
def consume_file(
    file_id: str,
    token_payload: dict = Depends(verify_clerk_token),
    db: Session = Depends(get_db)
):
    """Triggers single-use consumption and immediate purging of stored document data."""
    db_user = get_or_create_db_user(db, token_payload)

    res = RetentionCleanupService.delete_file_immediately(file_id, db_user.id, db)
    if res.get("status") in ["not_found", "unauthorized"]:
        raise HTTPException(status_code=404, detail="File not found, expired, or access denied.")

    return {"status": "consumed_and_purged", "file_id": file_id}

@router.get("/{file_id}/status", response_model=KnowledgeBaseStatusResponse)
@router.get("/{file_id}/knowledge-base", response_model=KnowledgeBaseStatusResponse)
def get_knowledge_base_status(
    file_id: str,
    token_payload: dict = Depends(verify_clerk_token),
    db: Session = Depends(get_db)
):
    """Returns processing & Knowledge Base progress; auto-starts extraction for old/queued documents."""
    db_user = get_or_create_db_user(db, token_payload)
    file_item = db.query(FileItem).filter(
        FileItem.id == file_id,
        FileItem.user_id == db_user.id,
        FileItem.cleanup_status == "active"
    ).first()
    if not file_item or file_item.single_use_consumed:
        raise HTTPException(status_code=404, detail="File not found, expired, or access denied.")

    kb = KnowledgeBaseService.get_or_create_kb(db, file_item)
    if kb.status in ("pending", "queued") and (kb.retry_count or 0) < 3:
        KnowledgeBaseService.enqueue_extraction(file_item.id)

    return KnowledgeBaseStatusResponse(
        file_id=file_item.id,
        status=kb.status,
        file_status=file_item.status,
        version=kb.version,
        total_pages=kb.total_pages,
        pages_processed=kb.pages_processed,
        last_completed_batch=kb.last_completed_batch,
        total_batches=kb.total_batches,
        total_words=kb.total_words,
        retry_count=kb.retry_count or 0,
        error_message=kb.error_message,
    )

@router.post("/{file_id}/knowledge-base/retry", response_model=KnowledgeBaseStatusResponse)
def retry_knowledge_base_extraction(
    file_id: str,
    token_payload: dict = Depends(verify_clerk_token),
    db: Session = Depends(get_db)
):
    """Resets retry counter and resumes processing from the last finished batch."""
    db_user = get_or_create_db_user(db, token_payload)
    file_item = db.query(FileItem).filter(
        FileItem.id == file_id,
        FileItem.user_id == db_user.id,
        FileItem.cleanup_status == "active"
    ).first()
    if not file_item or file_item.single_use_consumed:
        raise HTTPException(status_code=404, detail="File not found, expired, or access denied.")

    kb = KnowledgeBaseService.get_or_create_kb(db, file_item)
    if kb.status != "completed":
        kb.retry_count = 0
        kb.status = "queued"
        kb.error_message = None
        file_item.status = "queued"
        db.commit()
        KnowledgeBaseService.enqueue_extraction(file_item.id)

    return KnowledgeBaseStatusResponse(
        file_id=file_item.id,
        status=kb.status,
        file_status=file_item.status,
        version=kb.version,
        total_pages=kb.total_pages,
        pages_processed=kb.pages_processed,
        last_completed_batch=kb.last_completed_batch,
        total_batches=kb.total_batches,
        total_words=kb.total_words,
        retry_count=kb.retry_count or 0,
        error_message=kb.error_message,
    )

@router.post("/cleanup")
def trigger_retention_cleanup(db: Session = Depends(get_db)):
    """Triggers automated data retention cleanup operation."""
    return RetentionCleanupService.purge_expired_files(db)


