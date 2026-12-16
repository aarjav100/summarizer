import json
import re
import threading
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.database.models import DocumentKnowledgeBase, FileItem
from app.services.llm.provider import LLMProviderService

KB_KEYS = (
    "headings",
    "key_points",
    "definitions",
    "dates",
    "numbers",
    "tables",
    "subjects",
    "course_codes",
    "credits",
    "units",
    "topics",
    "books",
    "marking_scheme",
    "action_items",
)

_ACTIVE_JOBS: Dict[str, threading.Thread] = {}
_JOBS_LOCK = threading.Lock()


def empty_kb_structure() -> Dict[str, List[Any]]:
    return {k: [] for k in KB_KEYS}


def _split_pages(raw_text: str) -> List[Tuple[int, str]]:
    """Splits extracted text into (page_number, page_text) tuples."""
    text = (raw_text or "").strip()
    if not text:
        return []

    parts = re.split(r"(?=--- Page \d+ ---)", text)
    pages: List[Tuple[int, str]] = []
    for idx, part in enumerate(parts, start=1):
        cleaned = part.strip()
        if not cleaned:
            continue
        m = re.match(r"--- Page (\d+) ---\s*(.*)", cleaned, flags=re.DOTALL)
        if m:
            pages.append((int(m.group(1)), m.group(2).strip()))
        else:
            pages.append((idx, cleaned))
    return pages


def _build_page_batches(pages: List[Tuple[int, str]], max_chars: int = 5500) -> List[List[Tuple[int, str]]]:
    """Groups pages into small batches respecting max_chars per LLM call."""
    batches: List[List[Tuple[int, str]]] = []
    current: List[Tuple[int, str]] = []
    current_len = 0

    for pnum, ptext in pages:
        entry_len = len(ptext) + 25
        if current and current_len + entry_len > max_chars:
            batches.append(current)
            current = [(pnum, ptext)]
            current_len = entry_len
        elif entry_len > max_chars:
            if current:
                batches.append(current)
                current = []
                current_len = 0
            # Split oversized single page into sub-chunks with the same page number
            for i in range(0, len(ptext), max_chars):
                batches.append([(pnum, ptext[i : i + max_chars])])
        else:
            current.append((pnum, ptext))
            current_len += entry_len

    if current:
        batches.append(current)
    return batches


def _parse_json_object(raw_response: str) -> Dict[str, Any]:
    """Extracts a JSON object from LLM output, tolerating markdown code fences."""
    txt = (raw_response or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt)
        txt = re.sub(r"\s*```$", "", txt)

    try:
        parsed = json.loads(txt)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        start = txt.find("{")
        end = txt.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(txt[start : end + 1])
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                pass
    return {}


def _dedup_signature(item: Any) -> str:
    if isinstance(item, dict):
        # Ignore page when deduplicating identical facts, or merge pages/details
        core = {k: v for k, v in item.items() if k not in ("page", "page_number", "pages")}
        return json.dumps(core, sort_keys=True, ensure_ascii=False).lower().strip()
    return str(item).lower().strip()


def merge_kb_data(existing: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, List[Any]]:
    """Merges new batch items into existing structured KB data without losing details or page refs."""
    merged = empty_kb_structure()
    for key in KB_KEYS:
        seen: Dict[str, int] = {}
        combined: List[Any] = []
        for source in (existing.get(key) or [], incoming.get(key) or []):
            if not isinstance(source, list):
                continue
            for item in source:
                if item in (None, "", {}):
                    continue
                sig = _dedup_signature(item)
                if not sig:
                    continue
                if sig in seen and isinstance(item, dict) and isinstance(combined[seen[sig]], dict):
                    # Preserve additional page numbers when same item spans pages
                    prev = combined[seen[sig]]
                    prev_pages = prev.get("pages") or ([prev["page"]] if prev.get("page") is not None else [])
                    new_page = item.get("page") or item.get("page_number")
                    if new_page is not None and new_page not in prev_pages:
                        prev_pages.append(new_page)
                        prev["pages"] = prev_pages
                    continue
                if sig not in seen:
                    seen[sig] = len(combined)
                    combined.append(item)
        merged[key] = combined
    return merged


class KnowledgeBaseService:
    """Extracts and persists structured JSON Knowledge Base across all document pages in batches."""

    @staticmethod
    def get_or_create_kb(db: Session, file_item: FileItem) -> DocumentKnowledgeBase:
        kb = db.query(DocumentKnowledgeBase).filter(DocumentKnowledgeBase.file_id == file_item.id).first()
        if not kb:
            pages = _split_pages(file_item.ocr_extracted_text or "")
            total_pages = len({p for p, _ in pages}) if pages else 0
            total_words = len((file_item.ocr_extracted_text or "").split())
            kb = DocumentKnowledgeBase(
                id=str(uuid.uuid4()),
                file_id=file_item.id,
                status="pending",
                version=1,
                total_pages=total_pages,
                pages_processed=0,
                last_completed_batch=0,
                total_batches=0,
                total_words=total_words,
                structured_data=empty_kb_structure(),
            )
            db.add(kb)
            db.commit()
            db.refresh(kb)
        return kb

    @staticmethod
    def extract_batch_with_retry(
        batch: List[Tuple[int, str]],
        filename: str,
        model_id: str = "auto-router",
        max_retries: int = 3,
    ) -> Dict[str, Any]:
        batch_text = "\n\n".join([f"--- Page {pnum} ---\n{ptext}" for pnum, ptext in batch])
        prompt = (
            f"Extract structured knowledge from '{filename}' pages below.\n"
            "Return ONLY a valid JSON object with these keys (use empty [] if none found in these pages):\n"
            "{\n"
            '  "headings": [{"title": "", "page": 1}],\n'
            '  "key_points": [{"point": "", "page": 1}],\n'
            '  "definitions": [{"term": "", "definition": "", "page": 1}],\n'
            '  "dates": [{"date": "", "context": "", "page": 1}],\n'
            '  "numbers": [{"value": "", "context": "", "page": 1}],\n'
            '  "tables": [{"title": "", "markdown": "", "page": 1}],\n'
            '  "subjects": [{"name": "", "code": "", "credits": "", "page": 1}],\n'
            '  "course_codes": [{"code": "", "subject": "", "page": 1}],\n'
            '  "credits": [{"subject": "", "credits": "", "page": 1}],\n'
            '  "units": [{"unit": "", "subject": "", "title": "", "topics": [""], "page": 1}],\n'
            '  "topics": [{"topic": "", "unit": "", "page": 1}],\n'
            '  "books": [{"title": "", "author": "", "subject": "", "page": 1}],\n'
            '  "marking_scheme": [{"component": "", "marks": "", "page": 1}],\n'
            '  "action_items": [{"task": "", "deadline": "", "page": 1}]\n'
            "}\n"
            "Rules: Store the exact page number with every item. Never invent or guess information.\n\n"
            f"Pages:\n{batch_text}"
        )
        sys_prompt = (
            "You are a precise document knowledge extractor. Output valid JSON only. "
            "Never invent facts not present in the provided pages."
        )

        last_err: Optional[Exception] = None
        for attempt in range(max_retries):
            try:
                res = LLMProviderService.generate_completion(
                    prompt=prompt,
                    system_prompt=sys_prompt,
                    model_id=model_id,
                    temperature=0.1,
                    filename=filename,
                    max_tokens=1600,
                )
                return _parse_json_object(res["content"])
            except Exception as err:
                last_err = err
                if attempt < max_retries - 1:
                    time.sleep(2 ** (attempt + 1))
        raise RuntimeError(f"Knowledge Base batch extraction failed: {last_err}") from last_err

    @staticmethod
    def run_extraction_sync(
        file_id: str,
        model_id: str = "auto-router",
        batch_char_limit: int = 5500,
        db: Optional[Session] = None,
    ) -> DocumentKnowledgeBase:
        """Runs or resumes batched extraction across ALL pages of a document."""
        owns_session = db is None
        session = db or SessionLocal()
        try:
            file_item = session.query(FileItem).filter(FileItem.id == file_id).first()
            if not file_item:
                raise ValueError(f"File {file_id} not found")

            kb = KnowledgeBaseService.get_or_create_kb(session, file_item)
            pages = _split_pages(file_item.ocr_extracted_text or "")
            if not pages:
                kb.status = "completed"
                kb.total_pages = 0
                kb.pages_processed = 0
                kb.total_batches = 0
                session.commit()
                session.refresh(kb)
                return kb

            batches = _build_page_batches(pages, max_chars=batch_char_limit)
            total_pages = len({p for p, _ in pages})
            kb.total_pages = total_pages
            kb.total_batches = len(batches)
            kb.total_words = len((file_item.ocr_extracted_text or "").split())
            kb.status = "processing"
            kb.error_message = None
            session.commit()

            start_batch = max(0, min(kb.last_completed_batch, len(batches)))
            merged_data = dict(kb.structured_data or empty_kb_structure())

            for batch_idx in range(start_batch, len(batches)):
                batch = batches[batch_idx]
                try:
                    extracted = KnowledgeBaseService.extract_batch_with_retry(
                        batch=batch,
                        filename=file_item.filename,
                        model_id=model_id,
                    )
                    merged_data = merge_kb_data(merged_data, extracted)
                    done_pages = {p for b in batches[: batch_idx + 1] for p, _ in b}
                    kb.structured_data = merged_data
                    kb.last_completed_batch = batch_idx + 1
                    kb.pages_processed = len(done_pages)
                    kb.updated_at = datetime.utcnow()
                    session.commit()
                except Exception as batch_err:
                    kb.status = "failed"
                    kb.error_message = str(batch_err)
                    kb.updated_at = datetime.utcnow()
                    session.commit()
                    session.refresh(kb)
                    return kb

            kb.status = "completed"
            kb.pages_processed = total_pages
            kb.error_message = None
            kb.updated_at = datetime.utcnow()
            session.commit()
            session.refresh(kb)
            return kb
        finally:
            if owns_session:
                session.close()

    @staticmethod
    def enqueue_extraction(file_id: str, model_id: str = "auto-router") -> None:
        """Starts background extraction for file_id if not already running."""
        with _JOBS_LOCK:
            existing = _ACTIVE_JOBS.get(file_id)
            if existing and existing.is_alive():
                return

            def _worker():
                try:
                    KnowledgeBaseService.run_extraction_sync(file_id=file_id, model_id=model_id)
                except Exception as exc:
                    print(f"[KB BACKGROUND ERROR] file_id={file_id}: {exc}")
                finally:
                    with _JOBS_LOCK:
                        _ACTIVE_JOBS.pop(file_id, None)

            t = threading.Thread(target=_worker, daemon=True)
            _ACTIVE_JOBS[file_id] = t
            t.start()
