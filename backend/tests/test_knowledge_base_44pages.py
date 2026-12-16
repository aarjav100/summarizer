import json
import re
import time
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.database.connection import SessionLocal, get_db
from app.database.models import DocumentKnowledgeBase, SummaryResult
from app.schemas.schemas import LLMUsageMetrics
from app.services.knowledge_base.extractor import KnowledgeBaseService
from app.services.llm.provider import LLMProviderService
from app.config.settings import settings

client = TestClient(app)
USER_HEADER = {"Authorization": "Bearer user_kb_test_44"}


def _get_test_db():
    override = app.dependency_overrides.get(get_db)
    if override:
        return next(override())
    return SessionLocal()


def _build_44_page_pdf() -> bytes:
    """Builds a valid 44-page PDF with distinct content on every page including Page 44."""
    objs = []
    page_ids = []
    next_id = 4
    for _ in range(1, 45):
        page_ids.append(next_id)
        next_id += 2

    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objs.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    objs.append(f"2 0 obj << /Type /Pages /Kids [{kids_str}] /Count 44 >> endobj\n".encode())
    objs.append(b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")

    for idx, p in enumerate(range(1, 45)):
        pid = page_ids[idx]
        cid = pid + 1
        if p == 44:
            line1 = "Subject: CS440 Quantum Computing - 4 Credits"
            line2 = "Book: Nielsen and Chuang Quantum Computation. Marking: 70 End Sem + 30 Internal."
        else:
            line1 = f"Subject: CS{100 + p} Module {p} Systems - 3 Credits"
            line2 = f"Unit {p}: Core algorithms and architecture topic on page {p}."

        stream = f"BT /F1 12 Tf 50 720 Td ({line1}) Tj 0 -24 Td ({line2}) Tj ET".encode()
        objs.append(
            f"{pid} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {cid} 0 R /Resources << /Font << /F1 3 0 R >> >> >> endobj\n".encode()
        )
        objs.append(
            f"{cid} 0 obj << /Length {len(stream)} >> stream\n".encode()
            + stream
            + b"\nendstream endobj\n"
        )

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode())
    pdf.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF".encode())
    return bytes(pdf)


def test_knowledge_base_44_page_pdf_end_to_end():
    pdf_bytes = _build_44_page_pdf()

    with patch("app.services.knowledge_base.extractor.KnowledgeBaseService.enqueue_extraction"):
        up_res = client.post(
            "/api/v1/files/upload",
            data={"project_id": "proj-kb", "file_type": "pdf", "is_single_use": "false"},
            files={"file": ("syllabus_44.pdf", pdf_bytes, "application/pdf")},
            headers=USER_HEADER,
        )
    assert up_res.status_code == 202
    assert up_res.json()["status"] == "queued"
    file_id = up_res.json()["id"]

    llm_calls = {"extract": 0, "format": 0, "tokens": 0}

    def fake_llm(prompt, system_prompt=None, model_id="auto-router", temperature=0.3, filename=None, max_tokens=2048, reasoning_effort=None):
        p_tok = max(10, len(prompt) // 4)
        c_tok = 80
        llm_calls["tokens"] += p_tok + c_tok
        metrics = LLMUsageMetrics(
            model_name="openai/gpt-oss-20b" if "Extract" in prompt else "llama-3.3-70b-versatile",
            provider="Groq",
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=p_tok + c_tok,
            response_time_ms=5.0,
            estimated_cost_usd=0.0,
        )
        if "Extract facts from" in prompt:
            llm_calls["extract"] += 1
            # Simulate invalid JSON on call 2 to verify batch-splitting & retry
            if llm_calls["extract"] == 2:
                return {"content": "not valid json {{{", "metrics": metrics}
            page_nums = [int(m) for m in re.findall(r"--- Page (\d+) ---", prompt)]
            subjects = []
            books = []
            for pnum in page_nums:
                if pnum == 44:
                    subjects.append({"name": "Quantum Computing", "code": "CS440", "credits": "4", "page": 44})
                    books.append({"title": "Nielsen and Chuang Quantum Computation", "author": "Nielsen", "subject": "CS440", "page": 44})
                else:
                    subjects.append({"name": f"Module {pnum} Systems", "code": f"CS{100+pnum}", "credits": "3", "page": pnum})
            return {
                "content": json.dumps({
                    "headings": [{"title": f"Page {pnum} Section", "page": pnum} for pnum in page_nums],
                    "key_points": [{"point": f"Key concept on page {pnum}", "page": pnum} for pnum in page_nums],
                    "subjects": subjects,
                    "books": books,
                }),
                "metrics": metrics,
            }

        llm_calls["format"] += 1
        return {
            "content": f"Generated summary including CS440 Quantum Computing (Page 44) and Nielsen and Chuang.\n\nPromptlen={len(prompt)}",
            "metrics": metrics,
        }

    t0 = time.perf_counter()
    with patch("app.services.llm.provider.LLMProviderService.generate_completion", side_effect=fake_llm):
        db_sess = _get_test_db()
        try:
            # Extract PDF text first (since enqueue_extraction was patched in upload)
            from app.database.models import FileItem
            from app.services.ocr.ocr_engine import OCREngineService
            f_row = db_sess.query(FileItem).filter(FileItem.id == file_id).first()
            f_row.ocr_extracted_text = OCREngineService.extract_text_from_pdf(pdf_bytes)
            db_sess.commit()

            kb_done = KnowledgeBaseService.run_extraction_sync(file_id=file_id, batch_token_limit=1600, db=db_sess)
            assert kb_done.status == "completed"
            assert kb_done.total_pages == 44
            assert kb_done.pages_processed == 44
            assert kb_done.total_batches < 44  # Token-packed batches (far fewer than 44 calls!)
            assert kb_done.model_used == "openai/gpt-oss-20b"
            kb_json = json.dumps(kb_done.structured_data)

            # Re-run extraction (resetting last_completed_batch=0) -> batch_cache hits all batches (0 new LLM calls!)
            calls_before_cache_test = llm_calls["extract"]
            kb_done.last_completed_batch = 0
            db_sess.commit()
            KnowledgeBaseService.run_extraction_sync(file_id=file_id, batch_token_limit=1600, db=db_sess)
            assert llm_calls["extract"] == calls_before_cache_test
        finally:
            db_sess.close()
    elapsed_ms = (time.perf_counter() - t0) * 1000
    print(f"\n[BENCHMARK 44-PAGE KB] batches={kb_done.total_batches}, extract_calls={llm_calls['extract']}, tokens={llm_calls['tokens']}, elapsed={elapsed_ms:.1f}ms")

    # Verify Page 44 information is in saved Knowledge Base
    assert "CS440" in kb_json
    assert "Quantum Computing" in kb_json
    assert "Nielsen and Chuang" in kb_json

    # Generate Detailed & Glossary from Knowledge Base, then verify caching & actual model reported
    with patch("app.services.llm.provider.LLMProviderService.generate_completion", side_effect=fake_llm):
        res1 = client.post(
            "/api/v1/summarize",
            json={"file_id": file_id, "summary_types": ["detailed", "glossary"], "model_id": "gpt-5.5"},
            headers=USER_HEADER,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert len(body1["summaries"]) == 2
        assert body1["metrics"]["model_name"] == "llama-3.3-70b-versatile"
        assert body1["coverage"]["model_used"] == "llama-3.3-70b-versatile"
        assert all(s["cached"] is False for s in body1["summaries"])
        assert "CS440" in body1["summaries"][0]["content"]
        calls_after_first = llm_calls["format"]

        # Second call returns cached results without calling LLM again
        res2 = client.post(
            "/api/v1/summarize",
            json={"file_id": file_id, "summary_types": ["detailed", "glossary"]},
            headers=USER_HEADER,
        )
        assert res2.status_code == 200
        assert all(s["cached"] is True for s in res2.json()["summaries"])
        assert llm_calls["format"] == calls_after_first

    # Delete document and verify Knowledge Base & cached summaries are deleted
    del_res = client.delete(f"/api/v1/files/{file_id}", headers=USER_HEADER)
    assert del_res.status_code == 200

    db = _get_test_db()
    try:
        assert db.query(DocumentKnowledgeBase).filter(DocumentKnowledgeBase.file_id == file_id).first() is None
        assert db.query(SummaryResult).filter(SummaryResult.file_id == file_id).first() is None
    finally:
        db.close()


def test_failed_model_backup_and_429_retry_after():
    """Simulates a bad OpenAI key/model + a Groq 429 Retry-After, verifying backup switch & actual model reporting."""
    sleep_calls = []

    class Fake429Error(Exception):
        status_code = 429
        def __init__(self):
            super().__init__("Error code: 429 - Rate limit reached. Please try again in 1.2s")
            self.response = MagicMock(headers={"retry-after": "1.2"})

    call_seq = {"n": 0}

    def fake_openai_compat(base_url, api_key, model_name, messages, temperature, default_prompt_tokens, max_tokens=4096, reasoning_effort=None):
        call_seq["n"] += 1
        # Call 1: OpenAI fails with 401 bad key -> switches to Groq backup
        if base_url is None:
            raise RuntimeError("401 Invalid API key")
        # Call 2: Groq hits 429 with Retry-After -> waits and retries
        if call_seq["n"] == 2:
            raise Fake429Error()
        return "Recovered via Groq backup!", 50, 20

    # Test _call_openai_compatible directly for 429 Retry-After sleep
    with patch("app.services.llm.provider.time.sleep", side_effect=lambda s: sleep_calls.append(s)):
        # Simulate OpenAI client raising Fake429Error once then succeeding
        mock_choice = MagicMock()
        mock_choice.message.content = "OK after 429"
        mock_usage = MagicMock(prompt_tokens=20, completion_tokens=10)
        mock_resp = MagicMock(choices=[mock_choice], usage=mock_usage)
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = [Fake429Error(), mock_resp]

        with patch("openai.OpenAI", return_value=mock_client):
            text, p, c = LLMProviderService._call_openai_compatible(
                "https://api.groq.com/openai/v1", "gsk_test", "openai/gpt-oss-20b",
                [{"role": "user", "content": "hi"}], 0.1, 10
            )
            assert text == "OK after 429"
            assert sleep_calls == [1.2]

    # Now test provider backup switch when OpenAI fails -> Groq succeeds & reports actual model
    def _fake_compat(*args, **kwargs):
        base_url = kwargs.get("base_url") if "base_url" in kwargs else (args[0] if args else None)
        if base_url is None:
            raise RuntimeError("401 invalid_api_key")
        return "Backup ok", 30, 15

    with patch.object(settings, "OPENAI_API_KEY", "sk-bad"), \
         patch.object(settings, "GROQ_API_KEY", "gsk-good"), \
         patch.object(LLMProviderService, "_call_openai_compatible", side_effect=_fake_compat):
        out = LLMProviderService.generate_completion(prompt="Hello", model_id="gpt-5.5")
        assert out["content"] == "Backup ok"
        assert out["metrics"].provider == "Groq"
        assert out["metrics"].model_name == "llama-3.3-70b-versatile"


def test_health_responds_while_44_page_pdf_processing():
    """Verifies /upload returns 202 queued and /health responds 200 immediately while a 44-page PDF is processing."""
    import threading
    pdf_bytes = _build_44_page_pdf()

    with patch("app.services.knowledge_base.extractor.KnowledgeBaseService.enqueue_extraction"):
        up_res = client.post(
            "/api/v1/files/upload",
            data={"project_id": "proj-health", "file_type": "pdf", "is_single_use": "false"},
            files={"file": ("concurrent_44.pdf", pdf_bytes, "application/pdf")},
            headers=USER_HEADER,
        )
    assert up_res.status_code == 202
    assert up_res.json()["status"] == "queued"
    file_id = up_res.json()["id"]

    started = threading.Event()
    allow_finish = threading.Event()

    def slow_extract(prompt, **kwargs):
        started.set()
        allow_finish.wait(timeout=5.0)
        page_nums = [int(m) for m in re.findall(r"--- Page (\d+) ---", prompt)]
        return {
            "content": json.dumps({"headings": [{"title": f"P{p}", "page": p} for p in page_nums]}),
            "metrics": LLMUsageMetrics(
                model_name="openai/gpt-oss-20b",
                provider="Groq",
                prompt_tokens=50,
                completion_tokens=30,
                total_tokens=80,
                response_time_ms=5.0,
                estimated_cost_usd=0.0,
            ),
        }

    # Check status endpoint while queued
    st_res = client.get(f"/api/v1/files/{file_id}/status", headers=USER_HEADER)
    assert st_res.status_code == 200
    assert st_res.json()["status"] in ("queued", "pending", "processing", "completed")

    # Run extraction in a background thread using test DB
    def _run_bg():
        db_sess = _get_test_db()
        try:
            from app.database.models import FileItem
            from app.services.ocr.ocr_engine import OCREngineService
            f_row = db_sess.query(FileItem).filter(FileItem.id == file_id).first()
            f_row.ocr_extracted_text = OCREngineService.extract_text_from_pdf(pdf_bytes)
            db_sess.commit()
            KnowledgeBaseService.run_extraction_sync(file_id=file_id, batch_token_limit=1600, db=db_sess)
        finally:
            db_sess.close()

    with patch("app.services.llm.provider.LLMProviderService.generate_completion", side_effect=slow_extract):
        t = threading.Thread(target=_run_bg, daemon=True)
        t.start()
        assert started.wait(timeout=5.0)

        # /health MUST respond 200 immediately while the 44-page PDF is actively processing
        h_res = client.get("/health")
        assert h_res.status_code == 200
        assert h_res.json()["status"] == "healthy"

        allow_finish.set()
        t.join(timeout=10.0)

    # Verify status endpoint reports completed 44/44 pages
    st_done = client.get(f"/api/v1/files/{file_id}/status", headers=USER_HEADER)
    assert st_done.status_code == 200
    assert st_done.json()["status"] == "completed"
    assert st_done.json()["pages_processed"] == 44

    # Cleanup
    client.delete(f"/api/v1/files/{file_id}", headers=USER_HEADER)
