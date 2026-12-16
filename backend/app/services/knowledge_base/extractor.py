import concurrent.futures
import hashlib
import json
import queue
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

_JOB_QUEUE: "queue.Queue[Tuple[str, str]]" = queue.Queue()
_QUEUED_IDS: set[str] = set()
_JOBS_LOCK = threading.Lock()
_WORKER_THREAD: Optional[threading.Thread] = None


def empty_kb_structure() -> Dict[str, List[Any]]:
    return {k: [] for k in KB_KEYS}


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _batch_content_hash(batch: List[Tuple[int, str]]) -> str:
    joined = "\n".join(f"{p}:{t}" for p, t in batch)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:24]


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


def _build_page_batches(pages: List[Tuple[int, str]], max_tokens: int = 1600) -> List[List[Tuple[int, str]]]:
    """Packs multiple pages into batches by token count (never 1 call per page unless a page exceeds budget)."""
    batches: List[List[Tuple[int, str]]] = []
    current: List[Tuple[int, str]] = []
    current_tokens = 0
    max_chars = max_tokens * 4

    for pnum, ptext in pages:
        entry_tokens = _estimate_tokens(ptext) + 12
        if current and current_tokens + entry_tokens > max_tokens:
            batches.append(current)
            current = [(pnum, ptext)]
            current_tokens = entry_tokens
        elif entry_tokens > max_tokens:
            if current:
                batches.append(current)
                current = []
                current_tokens = 0
            for i in range(0, len(ptext), max_chars):
                batches.append([(pnum, ptext[i : i + max_chars])])
        else:
            current.append((pnum, ptext))
            current_tokens += entry_tokens

    if current:
        batches.append(current)
    return batches


def _parse_json_object(raw_response: str) -> Optional[Dict[str, Any]]:
    """Extracts a JSON object from LLM output, returning None if invalid."""
    txt = (raw_response or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt)
        txt = re.sub(r"\s*```$", "", txt)

    try:
        parsed = json.loads(txt)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        start = txt.find("{")
        end = txt.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(txt[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except Exception:
                pass
    return None


def _dedup_signature(item: Any) -> str:
    if isinstance(item, dict):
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
    """Extracts and persists structured JSON Knowledge Base across all document pages in token-packed batches."""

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
                batch_cache={},
                structured_data=empty_kb_structure(),
            )
            db.add(kb)
            db.commit()
            db.refresh(kb)
        return kb

    @staticmethod
    def _split_batch_for_retry(batch: List[Tuple[int, str]]) -> List[List[Tuple[int, str]]]:
        """Splits a batch in half (by pages, or by text if 1 oversized page)."""
        if len(batch) > 1:
            mid = len(batch) // 2
            return [batch[:mid], batch[mid:]]
        pnum, ptext = batch[0]
        if len(ptext) > 400:
            mid = len(ptext) // 2
            return [[(pnum, ptext[:mid])], [(pnum, ptext[mid:])]]
        return []

    @staticmethod
    def extract_batch_with_retry(
        batch: List[Tuple[int, str]],
        filename: str,
        model_id: str = "groq-gpt-oss-20b",
        _depth: int = 0,
    ) -> Tuple[Dict[str, Any], str]:
        """Extracts compact JSON with low reasoning effort; splits batch and retries if too large or invalid JSON."""
        batch_text = "\n\n".join([f"--- Page {pnum} ---\n{ptext}" for pnum, ptext in batch])
        prompt = (
            f"Extract facts from '{filename}' into compact JSON (omit empty keys, include \"page\" on every item, never invent):\n"
            "Keys: headings[{title,page}], key_points[{point,page}], definitions[{term,definition,page}], "
            "dates[{date,context,page}], numbers[{value,context,page}], tables[{title,markdown,page}], "
            "subjects[{name,code,credits,page}], course_codes[{code,subject,page}], credits[{subject,credits,page}], "
            "units[{unit,subject,title,topics,page}], topics[{topic,unit,page}], books[{title,author,subject,page}], "
            "marking_scheme[{component,marks,page}], action_items[{task,deadline,page}].\n"
            f"Pages:\n{batch_text}"
        )
        sys_prompt = "Output compact valid JSON only. Never invent information."

        try:
            res = LLMProviderService.generate_completion(
                prompt=prompt,
                system_prompt=sys_prompt,
                model_id=model_id,
                temperature=0.1,
                filename=filename,
                max_tokens=1400,
                reasoning_effort="low",
            )
            parsed = _parse_json_object(res["content"])
            if parsed is not None:
                return parsed, res["metrics"].model_name
            raise ValueError("Invalid JSON returned by model")
        except Exception as err:
            err_lower = str(err).lower()
            should_split = (
                "invalid json" in err_lower
                or "413" in err_lower
                or "too large" in err_lower
                or "context_length" in err_lower
                or "request entity" in err_lower
            )
            if should_split and _depth < 3:
                halves = KnowledgeBaseService._split_batch_for_retry(batch)
                if halves:
                    combined = empty_kb_structure()
                    used_model = model_id
                    for half in halves:
                        half_data, used_model = KnowledgeBaseService.extract_batch_with_retry(
                            half, filename, model_id=model_id, _depth=_depth + 1
                        )
                        combined = merge_kb_data(combined, half_data)
                    return combined, used_model
            raise RuntimeError(f"Knowledge Base batch extraction failed: {err}") from err

    @staticmethod
    def run_extraction_sync(
        file_id: str,
        model_id: str = "groq-gpt-oss-20b",
        batch_token_limit: int = 1600,
        batch_char_limit: Optional[int] = None,
        max_workers: int = 2,
        db: Optional[Session] = None,
    ) -> DocumentKnowledgeBase:
        """Runs or resumes token-packed parallel extraction across ALL pages with per-batch hash caching."""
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

            effective_tok_limit = max(200, batch_char_limit // 4) if batch_char_limit else batch_token_limit
            batches = _build_page_batches(pages, max_tokens=effective_tok_limit)
            total_pages = len({p for p, _ in pages})
            kb.total_pages = total_pages
            kb.total_batches = len(batches)
            kb.total_words = len((file_item.ocr_extracted_text or "").split())
            kb.status = "processing"
            kb.error_message = None
            session.commit()

            start_batch = max(0, min(kb.last_completed_batch, len(batches)))
            merged_data = dict(kb.structured_data or empty_kb_structure())
            batch_cache = dict(kb.batch_cache or {})
            workers = max(1, min(max_workers, 2))

            def _process_one(b_idx: int) -> Tuple[int, Dict[str, Any], str, str]:
                b = batches[b_idx]
                b_hash = _batch_content_hash(b)
                if b_hash in batch_cache:
                    return b_idx, batch_cache[b_hash], b_hash, kb.model_used or model_id
                extracted, used_model = KnowledgeBaseService.extract_batch_with_retry(
                    batch=b,
                    filename=file_item.filename,
                    model_id=model_id,
                )
                return b_idx, extracted, b_hash, used_model

            # Process in parallel waves of `workers` (starting with 2) so progress saves cleanly in order
            for wave_start in range(start_batch, len(batches), workers):
                wave_indices = list(range(wave_start, min(wave_start + workers, len(batches))))
                try:
                    if len(wave_indices) == 1:
                        wave_results = [_process_one(wave_indices[0])]
                    else:
                        with concurrent.futures.ThreadPoolExecutor(max_workers=len(wave_indices)) as executor:
                            wave_results = list(executor.map(_process_one, wave_indices))

                    wave_results.sort(key=lambda x: x[0])
                    for b_idx, extracted, b_hash, used_model in wave_results:
                        batch_cache[b_hash] = extracted
                        merged_data = merge_kb_data(merged_data, extracted)
                        kb.model_used = used_model

                    last_done = wave_indices[-1] + 1
                    done_pages = {p for b in batches[:last_done] for p, _ in b}
                    kb.batch_cache = batch_cache
                    kb.structured_data = merged_data
                    kb.last_completed_batch = last_done
                    kb.pages_processed = len(done_pages)
                    kb.updated_at = datetime.utcnow()
                    session.commit()
                except Exception as wave_err:
                    kb.status = "failed"
                    kb.error_message = str(wave_err)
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
    def _ensure_worker_started() -> None:
        global _WORKER_THREAD
        with _JOBS_LOCK:
            if _WORKER_THREAD is not None and _WORKER_THREAD.is_alive():
                return

            def _single_worker_loop():
                while True:
                    file_id, model_id = _JOB_QUEUE.get()
                    try:
                        KnowledgeBaseService.process_document_job(file_id=file_id, model_id=model_id)
                    except Exception as exc:
                        print(f"[KB WORKER ERROR] file_id={file_id}: {exc}")
                    finally:
                        with _JOBS_LOCK:
                            _QUEUED_IDS.discard(file_id)
                        _JOB_QUEUE.task_done()

            _WORKER_THREAD = threading.Thread(target=_single_worker_loop, daemon=True, name="kb-single-worker")
            _WORKER_THREAD.start()

    @staticmethod
    def process_document_job(file_id: str, model_id: str = "groq-gpt-oss-20b", db: Optional[Session] = None) -> None:
        """Processes one queued document end-to-end (download -> parse/OCR -> chunk -> KB) with 3-retry cap."""
        owns_session = db is None
        session = db or SessionLocal()
        try:
            file_item = session.query(FileItem).filter(FileItem.id == file_id).first()
            if not file_item or file_item.cleanup_status == "deleted":
                return

            kb = KnowledgeBaseService.get_or_create_kb(session, file_item)
            if kb.retry_count >= 3:
                kb.status = "failed"
                file_item.status = "failed"
                kb.error_message = kb.error_message or "Max retries (3) reached."
                session.commit()
                return

            file_item.status = "processing"
            kb.status = "processing"
            session.commit()

            # Step 1: Extract text/tables/OCR if not yet extracted
            if not (file_item.ocr_extracted_text or "").strip():
                from app.services.ocr.ocr_engine import OCREngineService
                from app.services.speech.speech_engine import SpeechEngineService
                from app.services.crawler.web_scraper import WebScraperService
                from app.services.storage.supabase_storage import SupabaseStorageService
                from app.services.nlp.processor import NLPProcessorService
                from app.services.rag.pipeline import RAGPipelineService
                from app.database.models import DocumentChunk

                extracted_text = ""
                if file_item.source_url:
                    extracted_text = WebScraperService.scrape_url(file_item.source_url)
                else:
                    raw_bytes = SupabaseStorageService.load_file(
                        file_id=file_item.id,
                        filename=file_item.filename,
                        storage_url=file_item.storage_url,
                    )
                    if raw_bytes is None:
                        raise RuntimeError("Uploaded file bytes not found in storage.")
                    if file_item.file_type == "pdf":
                        extracted_text = OCREngineService.extract_text_from_pdf(raw_bytes)
                    elif file_item.file_type == "image":
                        ocr_res = OCREngineService.extract_text_from_image(raw_bytes)
                        extracted_text = ocr_res.get("ocr_text", "") if isinstance(ocr_res, dict) else str(ocr_res)
                    elif file_item.file_type in ("audio", "video"):
                        extracted_text = SpeechEngineService.transcribe_audio(raw_bytes)
                    else:
                        extracted_text = raw_bytes.decode("utf-8", errors="ignore")

                file_item.ocr_extracted_text = extracted_text
                session.commit()

                # Build RAG chunks
                try:
                    chunks = NLPProcessorService.structure_aware_chunking(extracted_text) or RAGPipelineService.split_into_chunks(extracted_text)
                    chunk_objs = [
                        DocumentChunk(
                            id=f"chk-{uuid.uuid4().hex[:6]}",
                            file_id=file_item.id,
                            chunk_index=c["chunk_index"],
                            content=c["content"],
                            page_number=c.get("page_number", 1),
                            timestamp_seconds=c.get("timestamp_seconds", 0.0),
                            embedding=RAGPipelineService.generate_dummy_embedding(c["content"]),
                        )
                        for c in chunks[:80]
                    ]
                    if chunk_objs:
                        session.bulk_save_objects(chunk_objs)
                    session.commit()
                except Exception as chunk_err:
                    print(f"[CHUNK WARNING] {file_id}: {chunk_err}")
                    session.rollback()

            # Step 2: Run batched Knowledge Base extraction
            kb = KnowledgeBaseService.run_extraction_sync(file_id=file_id, model_id=model_id, db=session)
            if kb.status == "completed":
                file_item.status = "completed"
                session.commit()
            else:
                kb.retry_count = (kb.retry_count or 0) + 1
                file_item.status = "failed"
                session.commit()
        except Exception as err:
            session.rollback()
            try:
                file_item = session.query(FileItem).filter(FileItem.id == file_id).first()
                kb = session.query(DocumentKnowledgeBase).filter(DocumentKnowledgeBase.file_id == file_id).first()
                if kb:
                    kb.retry_count = (kb.retry_count or 0) + 1
                    kb.status = "failed"
                    kb.error_message = str(err)
                if file_item:
                    file_item.status = "failed"
                session.commit()
            except Exception:
                session.rollback()
        finally:
            if owns_session:
                session.close()

    @staticmethod
    def enqueue_extraction(file_id: str, model_id: str = "groq-gpt-oss-20b") -> None:
        """Enqueues file_id on the single-worker background queue (1 job at a time)."""
        KnowledgeBaseService._ensure_worker_started()
        with _JOBS_LOCK:
            if file_id in _QUEUED_IDS:
                return
            _QUEUED_IDS.add(file_id)
            _JOB_QUEUE.put((file_id, model_id))

    @staticmethod
    def resume_incomplete_jobs() -> None:
        """Called on server startup to resume queued/interrupted jobs with retry_count < 3."""
        session = SessionLocal()
        try:
            interrupted = (
                session.query(DocumentKnowledgeBase)
                .filter(
                    DocumentKnowledgeBase.status.in_(["queued", "pending", "processing"]),
                    DocumentKnowledgeBase.retry_count < 3,
                )
                .all()
            )
            for kb in interrupted:
                print(f"[KB STARTUP RESUME] Re-queueing file_id={kb.file_id} from batch {kb.last_completed_batch}")
                KnowledgeBaseService.enqueue_extraction(kb.file_id)
        except Exception as err:
            print(f"[KB STARTUP RESUME WARNING] {err}")
        finally:
            if owns_session:
                session.close()
