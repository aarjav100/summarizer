from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
import uuid
from app.schemas.schemas import (
    SummaryRequest,
    SummaryResponse,
    SummaryItemResponse,
    LLMUsageMetrics,
    DocumentCoverage,
    KnowledgeBaseStatusResponse,
)
from app.services.summarizer.generator import SummaryGeneratorService
from app.services.knowledge_base.extractor import KnowledgeBaseService
from app.database.connection import get_db
from app.database.models import FileItem, SummaryResult

from app.api.auth import verify_clerk_token, get_or_create_db_user
from app.services.retention.cleanup import RetentionCleanupService

router = APIRouter(prefix="/summarize", tags=["Summarize"])


@router.post("", response_model=SummaryResponse)
def generate_summary(
    payload: SummaryRequest,
    token_payload: dict = Depends(verify_clerk_token),
    db: Session = Depends(get_db)
):
    """Generates or returns cached summary formats from the document's Knowledge Base."""
    db_user = get_or_create_db_user(db, token_payload)

    file_item = db.query(FileItem).filter(
        FileItem.id == payload.file_id,
        FileItem.user_id == db_user.id,
        FileItem.cleanup_status == "active"
    ).first()

    if not file_item or file_item.single_use_consumed:
        raise HTTPException(status_code=404, detail="File not found, expired, or access denied.")

    filename = file_item.filename
    is_single_use = file_item.is_single_use

    # Ensure Knowledge Base exists (handles old documents uploaded before KB pipeline)
    kb = KnowledgeBaseService.get_or_create_kb(db, file_item)

    if kb.status == "pending":
        if is_single_use:
            kb = KnowledgeBaseService.run_extraction_sync(
                file_id=file_item.id,
                model_id=payload.model_id or "auto-router",
                db=db,
            )
        else:
            KnowledgeBaseService.enqueue_extraction(file_item.id, model_id=payload.model_id or "auto-router")
            db.refresh(kb)

    if kb.status in ("pending", "processing"):
        # Never present a partial KB result as complete; let UI poll progress
        return SummaryResponse(
            file_id=file_item.id,
            summaries=[],
            metrics=LLMUsageMetrics(
                model_name=payload.model_id or "auto-router",
                provider="Knowledge Base",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                response_time_ms=0.0,
                estimated_cost_usd=0.0,
            ),
            coverage=DocumentCoverage(
                total_pages=kb.total_pages,
                summarized_pages=kb.pages_processed,
                remaining_pages=max(0, kb.total_pages - kb.pages_processed),
                total_words=kb.total_words,
                summarized_words=0,
                remaining_words=kb.total_words,
                chunk_char_limit=5500,
                chunks_processed=kb.last_completed_batch,
                total_chunks=kb.total_batches,
                model_used=payload.model_id or "auto-router",
            ),
            kb_status=KnowledgeBaseStatusResponse(
                file_id=file_item.id,
                status=kb.status,
                version=kb.version,
                total_pages=kb.total_pages,
                pages_processed=kb.pages_processed,
                last_completed_batch=kb.last_completed_batch,
                total_batches=kb.total_batches,
                total_words=kb.total_words,
                error_message=kb.error_message,
            ),
        )

    if kb.status == "failed":
        # Resume from last finished batch automatically
        kb = KnowledgeBaseService.run_extraction_sync(
            file_id=file_item.id,
            model_id=payload.model_id or "auto-router",
            db=db,
        )
        if kb.status != "completed":
            raise HTTPException(
                status_code=502,
                detail=f"Knowledge Base extraction failed at batch {kb.last_completed_batch}/{kb.total_batches}: {kb.error_message}",
            )

    # KB is completed -> check SummaryResult cache per (file_id, summary_type, version)
    summaries_out: list[SummaryItemResponse] = []
    uncached_types: list[str] = []
    actual_model_used: str = kb.model_used or payload.model_id or "auto-router"

    for stype in payload.summary_types:
        if not payload.force_regenerate:
            cached_row = (
                db.query(SummaryResult)
                .filter(
                    SummaryResult.file_id == file_item.id,
                    SummaryResult.summary_type == stype,
                    SummaryResult.version == kb.version,
                )
                .first()
            )
            if cached_row:
                if cached_row.model_name:
                    actual_model_used = cached_row.model_name
                title = stype.replace("_", " ").title()
                if stype not in ("glossary", "faq", "mcq"):
                    title = title + " Summary" if "summary" not in title.lower() else title
                summaries_out.append(
                    SummaryItemResponse(
                        summary_type=stype,
                        title=title,
                        content=cached_row.content,
                        cached=True,
                        version=cached_row.version,
                    )
                )
                continue
        uncached_types.append(stype)

    total_prompt = 0
    total_completion = 0
    total_cost = 0.0
    max_latency = 0.0

    if uncached_types:
        try:
            generated = SummaryGeneratorService.generate_from_knowledge_base(
                kb_data=kb.structured_data or {},
                total_pages=kb.total_pages,
                total_words=kb.total_words,
                requested_types=uncached_types,
                model_id=payload.model_id or "auto-router",
                filename=filename,
                file_id=file_item.id,
                kb_version=kb.version,
            )
        except RuntimeError as llm_err:
            raise HTTPException(status_code=502, detail=str(llm_err))

        for item in generated:
            m: LLMUsageMetrics = item["metrics"]
            if m.model_name and m.model_name != "knowledge-base":
                actual_model_used = m.model_name
            total_prompt += m.prompt_tokens
            total_completion += m.completion_tokens
            total_cost += m.estimated_cost_usd
            max_latency = max(max_latency, m.response_time_ms)

            # Upsert cached SummaryResult for (file_id, summary_type, version)
            existing_row = (
                db.query(SummaryResult)
                .filter(
                    SummaryResult.file_id == file_item.id,
                    SummaryResult.summary_type == item["summary_type"],
                    SummaryResult.version == kb.version,
                )
                .first()
            )
            if existing_row:
                existing_row.content = item["content"]
                existing_row.model_name = m.model_name
                existing_row.provider = m.provider
                existing_row.prompt_tokens = m.prompt_tokens
                existing_row.completion_tokens = m.completion_tokens
                existing_row.response_time_ms = m.response_time_ms
                existing_row.estimated_cost_usd = m.estimated_cost_usd
            else:
                db.add(
                    SummaryResult(
                        id=str(uuid.uuid4()),
                        file_id=file_item.id,
                        summary_type=item["summary_type"],
                        version=kb.version,
                        content=item["content"],
                        model_name=m.model_name,
                        provider=m.provider,
                        prompt_tokens=m.prompt_tokens,
                        completion_tokens=m.completion_tokens,
                        response_time_ms=m.response_time_ms,
                        estimated_cost_usd=m.estimated_cost_usd,
                    )
                )

            summaries_out.append(
                SummaryItemResponse(
                    summary_type=item["summary_type"],
                    title=item["title"],
                    content=item["content"],
                    cached=False,
                    version=kb.version,
                )
            )
        db.commit()

    kb_status_snap = KnowledgeBaseStatusResponse(
        file_id=file_item.id,
        status=kb.status,
        version=kb.version,
        total_pages=kb.total_pages,
        pages_processed=kb.pages_processed,
        last_completed_batch=kb.last_completed_batch,
        total_batches=kb.total_batches,
        total_words=kb.total_words,
        error_message=kb.error_message,
    )
    fid = file_item.id
    tot_pages = kb.total_pages
    tot_words = kb.total_words
    tot_batches = kb.total_batches

    if is_single_use:
        try:
            RetentionCleanupService.delete_file_immediately(payload.file_id, db_user.id, db)
        except Exception as cleanup_err:
            print(f"[SINGLE-USE AUTO-DELETE WARNING] Post-synthesis cleanup error: {cleanup_err}")

    return SummaryResponse(
        file_id=fid,
        summaries=summaries_out,
        metrics=LLMUsageMetrics(
            model_name=actual_model_used,
            provider="Knowledge Base",
            prompt_tokens=total_prompt,
            completion_tokens=total_completion,
            total_tokens=total_prompt + total_completion,
            response_time_ms=round(max_latency, 2),
            estimated_cost_usd=round(total_cost, 6),
        ),
        coverage=DocumentCoverage(
            total_pages=tot_pages,
            summarized_pages=tot_pages,
            remaining_pages=0,
            total_words=tot_words,
            summarized_words=tot_words,
            remaining_words=0,
            chunk_char_limit=5500,
            chunks_processed=tot_batches,
            total_chunks=tot_batches,
            next_chunk_offset=None,
            model_used=actual_model_used,
        ),
        kb_status=kb_status_snap,
    )
