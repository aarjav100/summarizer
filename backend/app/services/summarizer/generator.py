from typing import List, Dict, Any, Optional, Tuple
from app.services.llm.provider import LLMProviderService
from app.schemas.schemas import SummaryItemResponse, SummaryResponse, LLMUsageMetrics, DocumentCoverage

EXPERT_SUMMARIZER_SYSTEM_PROMPT = (
    "You are an expert study assistant. Identify the document type, then explain its content in clear, simple language. "
    "Use headings, short paragraphs, bullets and tables. Use only facts from the document and cite page numbers. "
    "For a syllabus, include: overview, table of subjects with codes and credits, unit-wise topics for each subject, "
    "labs, marking scheme, recommended books and a study plan (label the plan as a suggestion)."
)

class SummaryGeneratorService:
    SUMMARY_PROMPTS = {
        "short": (
            "Write a Short Summary of about 60 words (50-75 words) in 2-3 clear sentences. Identify the document type, state its main purpose, and cite the key page number(s). No tables or long lists.\n\n"
            "Document: {file_name}\n"
            "Content:\n{extracted_text}\n\n"
            "Output only the ~60-word summary."
        ),
        "medium": (
            "Write a Medium Summary of about 350 words (300-420 words). Start by identifying the document type, then use clear Markdown headings, short paragraphs, bullet points, and a compact Markdown table (for example subjects/topics/key figures if present). Cite page numbers (e.g. [Page 1]). If this is a syllabus, cover the overview, subjects table (codes/credits), key units, labs, and marking scheme.\n\n"
            "Document: {file_name}\n"
            "Content:\n{extracted_text}\n\n"
            "Output only the formatted ~350-word summary."
        ),
        "detailed": (
            "Write a comprehensive Detailed Summary of 900+ words. Identify the document type, then explain every major section thoroughly using Markdown headings, short paragraphs, bullet points, and Markdown tables. Cite page numbers throughout (e.g. [Page 2]).\n"
            "If this is a syllabus, you MUST include all of the following sections:\n"
            "1. Overview\n"
            "2. Table of Subjects (with Subject Codes and Credits)\n"
            "3. Unit-wise Topics for each subject\n"
            "4. Labs / Practicals\n"
            "5. Marking / Evaluation Scheme\n"
            "6. Recommended Books\n"
            "7. Suggested Study Plan (explicitly labeled as a Suggestion)\n\n"
            "Document: {file_name}\n"
            "Content:\n{extracted_text}\n\n"
            "Output only the comprehensive 900+ word summary."
        ),
        "bullet": (
            "Convert the following document into a clean bullet-point list. Each bullet should capture one discrete fact, point, or entry. Use **bold** for key terms, names, or headers. Group related bullets under bold sub-headers if the document has multiple distinct sections. Do not write any paragraphs — bullets only.\n\n"
            "Document: {file_name}\n"
            "Content: {extracted_text}\n\n"
            "Output only the bullet list, nothing else."
        ),
        "takeaways": (
            "Extract the 4-6 most important takeaways from the following document. Each takeaway should be one bolded short title followed by a one-line explanation. Focus only on insights, outcomes, or high-value information — skip routine/filler details.\n\n"
            "Format each as:\n"
            "**Takeaway title** — explanation.\n\n"
            "Document: {file_name}\n"
            "Content: {extracted_text}\n\n"
            "Output only the list of takeaways, nothing else."
        ),
        "extracted_details": (
            "Extract and structure all factual details from the following document (names, dates, numbers, organizations, titles, contact info, etc.) into clearly labeled Markdown sections. Use **bold** for field labels and *italics* for dates. Use nested bullets for grouped/related details. Do not summarize or interpret — extract as-is, just organized.\n\n"
            "Document: {file_name}\n"
            "Content: {extracted_text}\n\n"
            "Output only the extracted details, nothing else."
        ),
        "action_items": (
            "Identify all action items, tasks, deadlines, or next steps mentioned or implied in the following document. Present each as a checkbox bullet with a bolded short action title, followed by any relevant deadline/date in italics.\n\n"
            "Format:\n"
            "- [ ] **Action title** — details (*deadline if any*)\n\n"
            "If no explicit action items exist, infer reasonable follow-up actions based on the document's context and label them \"(inferred)\".\n\n"
            "Document: {file_name}\n"
            "Content: {extracted_text}\n\n"
            "Output only the action item list, nothing else."
        ),
        "faq": (
            "Generate a set of 5-8 frequently asked questions (and answers) based on the following document. Questions should cover the most important or commonly-asked aspects of the content. Format each as:\n\n"
            "**Q: [question]**\n"
            "A: [answer]\n\n"
            "Keep answers concise (1-3 sentences) and grounded strictly in the document content.\n\n"
            "Document: {file_name}\n"
            "Content: {extracted_text}\n\n"
            "Output only the FAQ list, nothing else."
        ),
        "glossary": (
            "Create a structured Glossary of key terms, definitions, acronyms, and course codes from the following document data. "
            "Include page citations for every entry. Present it with a clean Markdown table (`| Term | Definition | Page |`) or clear bold definitions.\n\n"
            "Document: {file_name}\n"
            "Content:\n{extracted_text}\n\n"
            "Output only the Glossary, nothing else."
        ),
        "timeline": (
            "Extract a chronological timeline or chapter breakdown from the following document. If the document has explicit dates/events, list them in order. If it has sections/chapters instead of dates, list them in their logical sequence.\n\n"
            "Format each entry as:\n"
            "**[Date or Chapter #]** — Title/Event\n"
            "  - Brief description\n\n"
            "Order entries chronologically or sequentially as they appear in the source.\n\n"
            "Document: {file_name}\n"
            "Content: {extracted_text}\n\n"
            "Output only the timeline, nothing else."
        ),
        "mcq": (
            "You are a quiz generator. Based strictly on the following document content, generate 5 multiple-choice questions to test a reader's understanding and recall of the material.\n\n"
            "Rules:\n"
            "- Each question must be answerable using only information present in the document — do not invent facts.\n"
            "- Provide 4 options (A-D) per question, only one correct.\n"
            "- Vary question difficulty: 2 easy (direct recall), 2 medium (requires connecting two facts), 1 hard (requires inference from context).\n"
            "- Do not repeat the same fact across multiple questions.\n"
            "- If the document is short or lacks enough distinct facts for 5 questions, generate as many high-quality questions as the content supports (minimum 3) rather than padding with weak/duplicate questions.\n\n"
            "Format each question as:\n"
            "**Q1. [question]**\n"
            "A) [option]\n"
            "B) [option]\n"
            "C) [option]\n"
            "D) [option]\n"
            "**Answer:** [correct letter] — [1-line explanation citing the relevant part of the document]\n\n"
            "Document: {file_name}\n"
            "Content: {extracted_text}\n\n"
            "Output only the quiz questions, nothing else."
        ),
        "structured_json": (
            "Extract all relevant information from the following document and return it strictly as valid JSON. Do not include any explanation, commentary, or Markdown formatting — output raw JSON only.\n\n"
            "Use this general schema, adapting fields to fit the actual document type detected:\n"
            "{\n"
            "  \"document_type\": \"string\",\n"
            "  \"file_name\": \"string\",\n"
            "  \"summary\": \"string\",\n"
            "  \"sections\": [\n    {\n      \"title\": \"string\",\n      \"entries\": [\n        {\n          \"name\": \"string\",\n          \"subtitle\": \"string\",\n          \"date_range\": \"string\",\n          \"details\": [\"string\"]\n        }\n      ]\n    }\n  ]\n}\n\n"
            "Document: {file_name}\n"
            "Content: {extracted_text}\n\n"
            "Output only the JSON object, nothing else."
        ),
        "html_website": (
            "You are a professional content summarizer for a web app. Given the content of a website or URL, produce a summary that is well-structured, information-rich, and visually easy to scan.\n\n"
            "OUTPUT FORMAT: Return valid HTML (no <html>/<head>/<body> tags — just the inner content) so it can be directly rendered in a web app.\n\n"
            "FORMATTING RULES:\n"
            "1. Use <h2> for main section headings and <h3> for sub-headings.\n"
            "2. Use <ul><li> for feature lists, bullet points, or key facts.\n"
            "3. Highlight important keywords, product names, numbers, and key terms using:\n"
            "   - <strong style=\"color:#2563eb;\"> for the single most important term/name\n"
            "   - <span style=\"color:#059669; font-weight:600;\"> for key features or benefits\n"
            "   - <span style=\"color:#d97706; font-weight:600;\"> for warnings, caveats, or things to verify\n"
            "   - <em> for supporting/secondary emphasis\n"
            "4. Keep paragraphs short (2-3 sentences max).\n"
            "5. Do not overuse colors — only highlight genuinely important words.\n\n"
            "CONTENT RULES:\n"
            "1. Structure the summary into clear sections:\n"
            "   - What it is (one-line definition + purpose)\n"
            "   - Key Features (bulleted, with feature names highlighted)\n"
            "   - Who it's for (target audience)\n"
            "   - Pricing / Cost (if applicable)\n"
            "   - Privacy / Trust notes (if applicable)\n"
            "   - Contact / Next steps (if applicable)\n"
            "2. Prioritize facts, numbers, names, and concrete details over vague description.\n"
            "3. Do not hallucinate — only include what is present in the source content.\n"
            "4. If something seems questionable, add a short '<span style=\"color:#d97706; font-weight:600;\">⚠️ Worth Checking</span>' note.\n"
            "5. End with a one-line 'Bottom Line' takeaway in bold.\n\n"
            "Document: {file_name}\n"
            "Content: {extracted_text}\n\n"
            "Output only the inner HTML content, nothing else."
        )
    }

    MAX_TOKENS_BY_TYPE = {
        "short": 300,
        "medium": 1500,
        "detailed": 4096,
        "bullet": 2048,
        "takeaways": 1500,
        "glossary": 2500,
        "extracted_details": 3000,
        "action_items": 1500,
        "faq": 2500,
        "timeline": 2048,
        "mcq": 2500,
        "structured_json": 3500,
        "html_website": 3000,
    }

    KB_FORMAT_FIELDS = {
        "short": ("headings", "subjects", "key_points"),
        "medium": ("headings", "subjects", "course_codes", "credits", "units", "marking_scheme", "books", "key_points"),
        "detailed": (
            "headings", "subjects", "course_codes", "credits", "units", "topics",
            "tables", "marking_scheme", "books", "definitions", "key_points", "dates", "numbers", "action_items",
        ),
        "bullet": ("headings", "key_points", "topics", "units"),
        "takeaways": ("headings", "key_points", "marking_scheme", "action_items"),
        "glossary": ("definitions", "course_codes", "subjects", "topics"),
        "faq": ("headings", "definitions", "key_points", "marking_scheme", "books"),
        "timeline": ("dates", "headings", "units", "action_items"),
        "mcq": ("definitions", "key_points", "subjects", "units", "marking_scheme", "numbers"),
        "action_items": ("action_items", "marking_scheme", "units", "books"),
        "extracted_details": (
            "headings", "subjects", "course_codes", "credits", "units", "topics",
            "tables", "marking_scheme", "books", "definitions", "key_points", "dates", "numbers", "action_items",
        ),
        "structured_json": (
            "headings", "subjects", "course_codes", "credits", "units", "topics",
            "tables", "marking_scheme", "books", "definitions", "key_points", "dates", "numbers", "action_items",
        ),
    }

    @staticmethod
    def _split_into_sections(text: str, max_chars: int = 12000) -> List[str]:
        """Splits a long document along page boundaries into sections for map-reduce summarization."""
        import re
        pages = re.split(r'(?=--- Page \d+ ---)', text)
        pages = [p.strip() for p in pages if p.strip()]
        if not pages:
            return [text[i:i + max_chars] for i in range(0, len(text), max_chars)]

        sections: List[str] = []
        current = ""
        for page in pages:
            if len(current) + len(page) + 2 <= max_chars:
                current = f"{current}\n\n{page}".strip() if current else page
            else:
                if current:
                    sections.append(current)
                if len(page) > max_chars:
                    for i in range(0, len(page), max_chars):
                        sections.append(page[i:i + max_chars])
                    current = ""
                else:
                    current = page
        if current:
            sections.append(current)
        return sections

    @staticmethod
    def _get_model_chunk_budget(model_id: str, content_sample: str) -> Tuple[str, int, int, int]:
        """Returns (resolved_model_id, single_shot_chars, chunk_chars, max_chunks_per_pass) based on model limits."""
        resolved = model_id
        if resolved == "auto-router":
            resolved = LLMProviderService._route_smart_model(content_sample[:2000])

        if "groq" in resolved:
            # Groq free-tier on-demand TPM limit is ~8,000 TPM (~2,000-2,500 input tokens safe per call)
            return resolved, 9000, 6500, 6
        if resolved in ("deepseek-r1", "grok-2", "openrouter-auto"):
            return resolved, 16000, 10000, 10
        # OpenAI / Anthropic / Gemini
        return resolved, 24000, 14000, 12

    @staticmethod
    def _count_pages_and_words(text: str) -> Tuple[int, int]:
        import re
        page_nums = [int(m) for m in re.findall(r'--- Page (\d+) ---', text)]
        pages = len(set(page_nums)) if page_nums else (1 if text.strip() else 0)
        words = len(text.split())
        return pages, words

    @staticmethod
    def _prepare_document_context(
        content: str, model_id: str, filename: Optional[str], chunk_offset: int = 0
    ) -> Tuple[str, DocumentCoverage]:
        """Chunks document according to the active model's token/TPM limit and tracks pages & words left."""
        raw = (content or "").strip()
        total_pages, total_words = SummaryGeneratorService._count_pages_and_words(raw)
        resolved_model, single_shot_chars, chunk_chars, max_chunks = SummaryGeneratorService._get_model_chunk_budget(
            model_id, raw
        )

        if len(raw) <= single_shot_chars and chunk_offset == 0:
            coverage = DocumentCoverage(
                total_pages=total_pages,
                summarized_pages=total_pages,
                remaining_pages=0,
                total_words=total_words,
                summarized_words=total_words,
                remaining_words=0,
                chunk_char_limit=single_shot_chars,
                chunks_processed=1,
                total_chunks=1,
                next_chunk_offset=None,
                model_used=resolved_model,
            )
            return raw, coverage

        sections = SummaryGeneratorService._split_into_sections(raw, max_chars=chunk_chars)
        total_chunks = len(sections)
        start = max(0, min(chunk_offset, total_chunks))
        end = min(start + max_chunks, total_chunks)
        sections_to_process = sections[start:end]

        cumulative_text = "\n\n".join(sections[:end])
        summarized_pages, summarized_words = SummaryGeneratorService._count_pages_and_words(cumulative_text)
        summarized_pages = min(total_pages, summarized_pages)
        summarized_words = min(total_words, summarized_words)
        next_offset = end if end < total_chunks else None

        section_notes: List[str] = []
        for idx, sec in enumerate(sections_to_process, start=start):
            sec_prompt = (
                f"Extract and summarize all facts from Section {idx + 1} of '{filename or 'document'}'. "
                "Preserve page numbers, Markdown tables, subject codes, credits, unit-wise topics, labs, "
                "marking schemes, book titles, dates, numbers, and conclusions. Use only facts from the text.\n\n"
                f"Section {idx + 1} Content:\n{sec}"
            )
            res = LLMProviderService.generate_completion(
                prompt=sec_prompt,
                system_prompt=EXPERT_SUMMARIZER_SYSTEM_PROMPT,
                model_id=resolved_model,
                filename=filename,
                max_tokens=1024,
            )
            section_notes.append(f"### Section {idx + 1} Notes\n{res['content']}")

        coverage = DocumentCoverage(
            total_pages=total_pages,
            summarized_pages=summarized_pages,
            remaining_pages=max(0, total_pages - summarized_pages),
            total_words=total_words,
            summarized_words=summarized_words,
            remaining_words=max(0, total_words - summarized_words),
            chunk_char_limit=chunk_chars,
            chunks_processed=end,
            total_chunks=total_chunks,
            next_chunk_offset=next_offset,
            model_used=resolved_model,
        )
        return "\n\n".join(section_notes), coverage

    @staticmethod
    def generate_multimodal_summary(
        content: str,
        requested_types: List[str],
        model_id: str = "auto-router",
        filename: Optional[str] = None,
        file_id: str = "file-demo-id",
        chunk_offset: int = 0,
    ) -> SummaryResponse:
        import concurrent.futures

        processed_content, coverage = SummaryGeneratorService._prepare_document_context(
            content, model_id, filename, chunk_offset=chunk_offset
        )

        def get_single_summary(stype: str):
            instruction = SummaryGeneratorService.SUMMARY_PROMPTS.get(stype, "Summarize the following text effectively.")
            prompt = instruction.format(
                file_name=filename or "source",
                extracted_text=processed_content
            )
            max_tok = SummaryGeneratorService.MAX_TOKENS_BY_TYPE.get(stype, 2500)
            return LLMProviderService.generate_completion(
                prompt=prompt,
                system_prompt=EXPERT_SUMMARIZER_SYSTEM_PROMPT,
                model_id=model_id,
                filename=filename,
                max_tokens=max_tok,
            )

        # Generate each summary type in parallel to prevent gateway timeout
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(requested_types))) as executor:
            future_to_stype = {executor.submit(get_single_summary, stype): stype for stype in requested_types}
            
            results = {}
            errors = []
            for future in concurrent.futures.as_completed(future_to_stype):
                stype = future_to_stype[future]
                try:
                    results[stype] = future.result()
                except Exception as exc:
                    print(f"Summary generation for {stype} failed: {exc}")
                    errors.append(f"{stype}: {exc}")

        if not results and errors:
            raise RuntimeError("; ".join(errors))

        total_prompt_tokens = 0
        total_completion_tokens = 0
        total_cost = 0.0
        max_latency = 0.0
        summaries = []

        for stype in requested_types:
            res = results.get(stype)
            if not res:
                continue
            metrics: LLMUsageMetrics = res["metrics"]
            total_prompt_tokens += metrics.prompt_tokens
            total_completion_tokens += metrics.completion_tokens
            total_cost += metrics.estimated_cost_usd
            max_latency = max(max_latency, metrics.response_time_ms)

            title = stype.replace("_", " ").title() + " Summary"
            summaries.append(SummaryItemResponse(
                summary_type=stype,
                title=title,
                content=res["content"]
            ))

        combined_metrics = LLMUsageMetrics(
            model_name=model_id,
            provider="AI Router",
            prompt_tokens=total_prompt_tokens,
            completion_tokens=total_completion_tokens,
            total_tokens=total_prompt_tokens + total_completion_tokens,
            response_time_ms=round(max_latency, 2),
            estimated_cost_usd=round(total_cost, 6)
        )

        return SummaryResponse(
            file_id=file_id,
            summaries=summaries,
            metrics=combined_metrics,
            coverage=coverage,
        )

    @staticmethod
    def _select_kb_subset(kb_data: Dict[str, Any], stype: str) -> str:
        """Selects only the Knowledge Base fields needed by the requested format."""
        import json
        fields = SummaryGeneratorService.KB_FORMAT_FIELDS.get(
            stype, ("headings", "key_points", "definitions", "subjects", "units", "tables")
        )
        subset: Dict[str, Any] = {}
        for f in fields:
            val = kb_data.get(f)
            if val:
                subset[f] = val
        if not subset:
            subset = {k: v for k, v in kb_data.items() if v}
        return json.dumps(subset, ensure_ascii=False, indent=2)

    @staticmethod
    def generate_from_knowledge_base(
        kb_data: Dict[str, Any],
        total_pages: int,
        total_words: int,
        requested_types: List[str],
        model_id: str = "auto-router",
        filename: Optional[str] = None,
        file_id: str = "file-demo-id",
        kb_version: int = 1,
    ) -> List[Dict[str, Any]]:
        """Generates requested summary formats from the saved structured Knowledge Base."""
        import json as _json

        results: List[Dict[str, Any]] = []
        for stype in requested_types:
            if stype == "structured_json":
                content = f"```json\n{_json.dumps(kb_data, ensure_ascii=False, indent=2)}\n```"
                results.append({
                    "summary_type": stype,
                    "title": "Structured JSON",
                    "content": content,
                    "metrics": LLMUsageMetrics(
                        model_name="knowledge-base",
                        provider="Knowledge Base",
                        prompt_tokens=0,
                        completion_tokens=0,
                        total_tokens=0,
                        response_time_ms=0.0,
                        estimated_cost_usd=0.0,
                    ),
                    "version": kb_version,
                })
                continue

            kb_text = SummaryGeneratorService._select_kb_subset(kb_data, stype)
            # Keep detailed covering every section: if serialized KB > 9000 chars, compact JSON
            if len(kb_text) > 9000:
                compact = {k: v for k, v in _json.loads(kb_text).items() if v}
                kb_text = _json.dumps(compact, ensure_ascii=False, separators=(",", ":"))

            instruction = SummaryGeneratorService.SUMMARY_PROMPTS.get(stype, "Summarize the following Knowledge Base effectively.")
            prompt = instruction.format(
                file_name=filename or "source",
                extracted_text=kb_text[:12000],
            )
            max_tok = SummaryGeneratorService.MAX_TOKENS_BY_TYPE.get(stype, 2500)
            res = LLMProviderService.generate_completion(
                prompt=prompt,
                system_prompt=EXPERT_SUMMARIZER_SYSTEM_PROMPT,
                model_id=model_id,
                filename=filename,
                max_tokens=max_tok,
            )
            title = stype.replace("_", " ").title()
            if stype not in ("glossary", "faq", "mcq"):
                title = title + " Summary" if "summary" not in title.lower() else title
            results.append({
                "summary_type": stype,
                "title": title,
                "content": res["content"],
                "metrics": res["metrics"],
                "version": kb_version,
            })
        return results
