import io
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple


class OCREngineService:
    @staticmethod
    def _format_markdown_table(rows: List[List[Optional[str]]]) -> str:
        """Converts extracted table rows into a clean GitHub-Flavored Markdown table."""
        cleaned_rows: List[List[str]] = []
        max_cols = 0
        for row in rows:
            if not row:
                continue
            cells = [re.sub(r"\s+", " ", (cell or "").strip()).replace("|", "\\|") for cell in row]
            if any(cells):
                cleaned_rows.append(cells)
                max_cols = max(max_cols, len(cells))

        if not cleaned_rows or max_cols == 0:
            return ""

        normalized = [r + [""] * (max_cols - len(r)) for r in cleaned_rows]
        header = normalized[0]
        separator = ["---"] * max_cols
        lines = [
            "| " + " | ".join(header) + " |",
            "| " + " | ".join(separator) + " |",
        ]
        for row in normalized[1:]:
            lines.append("| " + " | ".join(row) + " |")
        return "\n".join(lines)

    @staticmethod
    def _is_page_number_line(line: str) -> bool:
        s = line.strip()
        return bool(
            re.fullmatch(r"(?:page\s*)?\d+(?:\s*(?:of|/)\s*\d+)?", s, flags=re.IGNORECASE)
        )

    @staticmethod
    def _strip_repeated_headers_footers(pages_lines: List[List[str]]) -> List[List[str]]:
        """Removes lines that repeat at the top or bottom across multiple pages."""
        if len(pages_lines) < 2:
            return pages_lines

        top_counts: Counter = Counter()
        bottom_counts: Counter = Counter()

        for lines in pages_lines:
            non_empty = [l.strip() for l in lines if l.strip()]
            if not non_empty:
                continue
            for l in non_empty[:2]:
                if len(l) <= 120:
                    top_counts[l] += 1
            for l in non_empty[-2:]:
                if len(l) <= 120:
                    bottom_counts[l] += 1

        threshold = max(2, int(len(pages_lines) * 0.4))
        repeated_tops = {k for k, v in top_counts.items() if v >= threshold}
        repeated_bottoms = {k for k, v in bottom_counts.items() if v >= threshold}

        cleaned_pages: List[List[str]] = []
        for lines in pages_lines:
            non_empty = [l for l in lines if l.strip()]
            out: List[str] = []
            for idx, line in enumerate(non_empty):
                stripped = line.strip()
                is_edge = idx < 2 or idx >= len(non_empty) - 2
                if is_edge and OCREngineService._is_page_number_line(stripped):
                    continue
                if idx < 2 and stripped in repeated_tops:
                    continue
                if idx >= len(non_empty) - 2 and stripped in repeated_bottoms:
                    continue
                out.append(line)
            cleaned_pages.append(out)
        return cleaned_pages

    @staticmethod
    def _ocr_pdf_page(page: Any) -> str:
        """Runs Tesseract OCR on a rendered pdfplumber page image when native text is absent."""
        try:
            import pytesseract

            pil_img = page.to_image(resolution=200).original
            return (pytesseract.image_to_string(pil_img) or "").strip()
        except Exception as ocr_err:
            print(f"[OCR WARNING] Scanned page OCR failed: {ocr_err}")
            return ""

    @staticmethod
    def extract_text_from_pdf(file_bytes: bytes) -> str:
        """Extracts text and Markdown tables from PDF pages, strips repeated headers/footers, and OCRs scanned pages."""
        try:
            import pdfplumber

            raw_page_texts: List[List[str]] = []
            page_tables: List[List[str]] = []

            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                for page in pdf.pages:
                    tables = page.find_tables() or []
                    table_bboxes: List[Tuple[float, float, float, float]] = [t.bbox for t in tables]

                    md_tables: List[str] = []
                    for t in tables:
                        md = OCREngineService._format_markdown_table(t.extract() or [])
                        if md:
                            md_tables.append(md)

                    if table_bboxes:
                        def _not_inside_tables(obj: Dict[str, Any]) -> bool:
                            x0 = obj.get("x0", 0)
                            top = obj.get("top", 0)
                            x1 = obj.get("x1", 0)
                            bottom = obj.get("bottom", 0)
                            cx = (x0 + x1) / 2
                            cy = (top + bottom) / 2
                            for bx0, btop, bx1, bbottom in table_bboxes:
                                if bx0 <= cx <= bx1 and btop <= cy <= bbottom:
                                    return False
                            return True

                        filtered_page = page.filter(_not_inside_tables)
                        text = (filtered_page.extract_text(layout=False) or "").strip()
                    else:
                        text = (page.extract_text(layout=False) or "").strip()

                    has_images = bool(getattr(page, "images", None))
                    if (len(text) < 80 and not md_tables) or (has_images and len(text) < 150):
                        ocr_text = OCREngineService._ocr_pdf_page(page)
                        if ocr_text and len(ocr_text) > len(text):
                            text = ocr_text

                    raw_page_texts.append(text.splitlines() if text else [])
                    page_tables.append(md_tables)

            cleaned_pages = OCREngineService._strip_repeated_headers_footers(raw_page_texts)

            sections: List[str] = []
            for idx, (lines, md_tables) in enumerate(zip(cleaned_pages, page_tables), start=1):
                body_parts: List[str] = []
                prose = "\n".join(lines).strip()
                if prose:
                    body_parts.append(prose)
                if md_tables:
                    body_parts.append("\n\n".join(md_tables))
                if body_parts:
                    sections.append(f"--- Page {idx} ---\n" + "\n\n".join(body_parts))

            if sections:
                return "\n\n".join(sections)
        except Exception as plumber_err:
            print(f"[PDFPLUMBER WARNING] Falling back to PyPDF2: {plumber_err}")

        try:
            import PyPDF2

            reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
            extracted: List[str] = []
            for idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    extracted.append(f"--- Page {idx} ---\n{txt}")
            if extracted:
                return "\n\n".join(extracted)
        except Exception as pypdf_err:
            print(f"[PYPDF2 WARNING] PDF extraction failed: {pypdf_err}")

        raise ValueError("Could not extract readable text from this PDF (it may be empty, encrypted, or scanned without OCR).")

    @staticmethod
    def extract_text_from_image(image_bytes: bytes) -> Dict[str, Any]:
        """Extracts text from uploaded image bytes using Tesseract OCR."""
        try:
            from PIL import Image
            import pytesseract

            img = Image.open(io.BytesIO(image_bytes))
            text = (pytesseract.image_to_string(img) or "").strip()
            if text:
                return {"ocr_text": text, "structured_json": {}, "description": "OCR extracted image text"}
        except Exception as err:
            print(f"[IMAGE OCR WARNING] {err}")

        return {
            "ocr_text": "",
            "structured_json": {},
            "description": "Image uploaded (OCR unavailable or no text detected).",
        }
