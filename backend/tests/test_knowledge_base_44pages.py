import json
import re
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.database.connection import SessionLocal, get_db
from app.database.models import DocumentKnowledgeBase, SummaryResult
from app.schemas.schemas import LLMUsageMetrics
from app.services.knowledge_base.extractor import KnowledgeBaseService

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
    # 1: Catalog, 2: Pages, 3: Font
    page_ids = []
    next_id = 4
    for p in range(1, 45):
        page_ids.append(next_id)
        next_id += 2  # page + content stream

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
    assert up_res.status_code == 200
    file_id = up_res.json()["id"]

    llm_calls = {"extract": 0, "format": 0}

    def fake_llm(prompt, system_prompt=None, model_id="auto-router", temperature=0.3, filename=None, max_tokens=2048):
        metrics = LLMUsageMetrics(
            model_name="mock-groq",
            provider="Groq",
            prompt_tokens=100,
            completion_tokens=100,
            total_tokens=200,
            response_time_ms=5.0,
            estimated_cost_usd=0.0,
        )
        if "Extract structured knowledge" in prompt:
            llm_calls["extract"] += 1
            # Simulate a failure across all 3 retries on batch 2 to test resume from last_completed_batch
            if llm_calls["extract"] in (2, 3, 4):
                raise RuntimeError("Simulated transient 429")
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

    with patch("app.services.llm.provider.LLMProviderService.generate_completion", side_effect=fake_llm), \
         patch("app.services.knowledge_base.extractor.time.sleep"):
        db_sess = _get_test_db()
        try:
            # First run hits simulated failure on batch 2
            kb_partial = KnowledgeBaseService.run_extraction_sync(file_id=file_id, batch_char_limit=1200, db=db_sess)
            assert kb_partial.status == "failed"
            assert kb_partial.last_completed_batch == 1
            assert kb_partial.pages_processed > 0
            assert kb_partial.pages_processed < 44

            # Second run resumes from batch 2 and completes all 44 pages
            kb_done = KnowledgeBaseService.run_extraction_sync(file_id=file_id, batch_char_limit=1200, db=db_sess)
            assert kb_done.status == "completed"
            assert kb_done.total_pages == 44
            assert kb_done.pages_processed == 44
            kb_json = json.dumps(kb_done.structured_data)
        finally:
            db_sess.close()

    # Verify Page 44 information is in saved Knowledge Base
    assert "CS440" in kb_json
    assert "Quantum Computing" in kb_json
    assert "Nielsen and Chuang" in kb_json

    # Generate Detailed & Glossary from Knowledge Base, then verify caching
    with patch("app.services.llm.provider.LLMProviderService.generate_completion", side_effect=fake_llm):
        res1 = client.post(
            "/api/v1/summarize",
            json={"file_id": file_id, "summary_types": ["detailed", "glossary"]},
            headers=USER_HEADER,
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert len(body1["summaries"]) == 2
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
        body2 = res2.json()
        assert all(s["cached"] is True for s in body2["summaries"])
        assert llm_calls["format"] == calls_after_first

        # force_regenerate=True calls LLM again
        res3 = client.post(
            "/api/v1/summarize",
            json={"file_id": file_id, "summary_types": ["detailed"], "force_regenerate": True},
            headers=USER_HEADER,
        )
        assert res3.status_code == 200
        assert res3.json()["summaries"][0]["cached"] is False
        assert llm_calls["format"] == calls_after_first + 1

    # Delete document and verify Knowledge Base & cached summaries are deleted
    del_res = client.delete(f"/api/v1/files/{file_id}", headers=USER_HEADER)
    assert del_res.status_code == 200

    db = _get_test_db()
    try:
        assert db.query(DocumentKnowledgeBase).filter(DocumentKnowledgeBase.file_id == file_id).first() is None
        assert db.query(SummaryResult).filter(SummaryResult.file_id == file_id).first() is None
    finally:
        db.close()
