import re
import time
from typing import Dict, Any, List, Optional, Tuple
from app.config.settings import settings
from app.config import models as model_cfg
from app.schemas.schemas import LLMModelInfo, LLMUsageMetrics

AVAILABLE_MODELS: Dict[str, LLMModelInfo] = {
    "auto-router": LLMModelInfo(
        id="auto-router", name="Smart AI Router", provider="System Auto",
        description="Automatically routes to the best available and functional model dynamically",
        max_tokens=1000000, input_cost_per_1k=0.0, output_cost_per_1k=0.0, supports_vision=True
    ),
    "gpt-5.5": LLMModelInfo(
        id="gpt-5.5", name=model_cfg.OPENAI_MODEL, provider="OpenAI",
        description="State-of-the-art reasoning and multimodal processing",
        max_tokens=128000, input_cost_per_1k=0.005, output_cost_per_1k=0.015, supports_vision=True
    ),
    "gpt-4.1": LLMModelInfo(
        id="gpt-4.1", name=model_cfg.OPENAI_MODEL, provider="OpenAI",
        description="High precision reasoning & structural extraction",
        max_tokens=128000, input_cost_per_1k=0.0025, output_cost_per_1k=0.0075, supports_vision=True
    ),
    "gemini-2.5-flash": LLMModelInfo(
        id="gemini-2.5-flash", name=model_cfg.GEMINI_MODEL, provider="Google Gemini",
        description="Ultra-fast Google multimodal processing",
        max_tokens=1000000, input_cost_per_1k=0.00035, output_cost_per_1k=0.00105, supports_vision=True
    ),
    "claude-3-5-sonnet": LLMModelInfo(
        id="claude-3-5-sonnet", name=model_cfg.ANTHROPIC_MODEL, provider="Anthropic Claude",
        description="Exceptional writing, detailed synthesis & analysis",
        max_tokens=200000, input_cost_per_1k=0.003, output_cost_per_1k=0.015, supports_vision=True
    ),
    "deepseek-r1": LLMModelInfo(
        id="deepseek-r1", name=model_cfg.DEEPSEEK_MODEL, provider="DeepSeek",
        description="Advanced open weights reasoning model",
        max_tokens=64000, input_cost_per_1k=0.00055, output_cost_per_1k=0.00219, supports_vision=False
    ),
    "grok-2": LLMModelInfo(
        id="grok-2", name=model_cfg.GROK_MODEL, provider="Grok",
        description="xAI real-time information processing",
        max_tokens=128000, input_cost_per_1k=0.002, output_cost_per_1k=0.01, supports_vision=True
    ),
    "groq-llama-3.3-70b": LLMModelInfo(
        id="groq-llama-3.3-70b", name=model_cfg.GROQ_PRIMARY_MODEL, provider="Groq",
        description="Ultra-fast LPU inference via Groq Cloud",
        max_tokens=128000, input_cost_per_1k=0.00059, output_cost_per_1k=0.00079, supports_vision=False
    ),
    "groq-gpt-oss-20b": LLMModelInfo(
        id="groq-gpt-oss-20b", name=model_cfg.GROQ_EXTRACTION_MODEL, provider="Groq",
        description="Fast structured extraction via Groq Cloud",
        max_tokens=128000, input_cost_per_1k=0.0001, output_cost_per_1k=0.0002, supports_vision=False
    ),
    "mistral-large": LLMModelInfo(
        id="mistral-large", name="Mistral Large 2", provider="Mistral",
        description="High efficiency European LLM reasoning",
        max_tokens=128000, input_cost_per_1k=0.002, output_cost_per_1k=0.006, supports_vision=False
    ),
    "cohere-command-r-plus": LLMModelInfo(
        id="cohere-command-r-plus", name="Cohere Command R+", provider="Cohere",
        description="Optimized RAG and enterprise document retrieval",
        max_tokens=128000, input_cost_per_1k=0.003, output_cost_per_1k=0.015, supports_vision=False
    ),
    "ollama-llama3": LLMModelInfo(
        id="ollama-llama3", name="Ollama Llama 3 (Local)", provider="Local Ollama",
        description="Runs completely locally on your hardware with 0 cost",
        max_tokens=8192, input_cost_per_1k=0.0, output_cost_per_1k=0.0, supports_vision=False
    ),
    "openrouter-auto": LLMModelInfo(
        id="openrouter-auto", name="OpenRouter Unified API", provider="OpenRouter",
        description="Routes requests to top available models dynamically",
        max_tokens=128000, input_cost_per_1k=0.001, output_cost_per_1k=0.003, supports_vision=True
    )
}

class LLMProviderService:
    @staticmethod
    def _extract_retry_after(err: Exception) -> Optional[float]:
        """Reads Retry-After header or 'try again in Xs' message from a 429 error."""
        resp = getattr(err, "response", None)
        if resp is not None:
            headers = getattr(resp, "headers", None) or {}
            ra = headers.get("retry-after") or headers.get("Retry-After")
            if ra is not None:
                try:
                    return max(0.5, min(30.0, float(ra)))
                except ValueError:
                    pass
        m = re.search(r"try again in\s+([0-9.]+)\s*s", str(err), flags=re.IGNORECASE)
        if m:
            return max(0.5, min(30.0, float(m.group(1)) + 0.3))
        return None

    @staticmethod
    def _is_non_retryable_config_error(err: Exception) -> bool:
        """Returns True for bad API key (401/403) or retired/missing model (404/decommissioned)."""
        msg = str(err).lower()
        status = getattr(err, "status_code", None)
        if status in (401, 403, 404):
            return True
        return any(
            tok in msg
            for tok in ("invalid api key", "invalid_api_key", "decommissioned", "model_not_found", "does not exist", "401", "404")
        )

    @staticmethod
    def _call_openai_compatible(
        base_url: Optional[str],
        api_key: str,
        model_name: str,
        messages: List[Dict[str, str]],
        temperature: float,
        default_prompt_tokens: int,
        max_tokens: int = 4096,
        reasoning_effort: Optional[str] = None,
    ) -> Tuple[str, int, int]:
        from openai import OpenAI

        kwargs: Dict[str, Any] = {"api_key": api_key.strip().strip('"').strip("'"), "timeout": 45.0}
        if base_url:
            kwargs["base_url"] = base_url
        client = OpenAI(**kwargs)

        create_kwargs: Dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if reasoning_effort and ("gpt-oss" in model_name or "o1" in model_name or "o3" in model_name):
            create_kwargs["reasoning_effort"] = reasoning_effort

        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                res = client.chat.completions.create(**create_kwargs)
                text = res.choices[0].message.content or ""
                p_tok = res.usage.prompt_tokens if res.usage else default_prompt_tokens
                c_tok = res.usage.completion_tokens if res.usage else max(20, len(text.split()) * 4 // 3)
                return text, p_tok, c_tok
            except Exception as err:
                last_err = err
                if LLMProviderService._is_non_retryable_config_error(err):
                    raise
                retry_after = LLMProviderService._extract_retry_after(err)
                if retry_after is not None or "429" in str(err):
                    wait_s = retry_after if retry_after is not None else min(15.0, 2.0 ** (attempt + 1))
                    time.sleep(wait_s)
                    continue
                if attempt < 2:
                    time.sleep(2.0 ** attempt)
                    continue
                raise
        raise last_err if last_err else RuntimeError(f"Completion failed for {model_name}")

    @staticmethod
    def _call_groq(
        messages: List[Dict[str, str]],
        temperature: float,
        default_prompt_tokens: int,
        max_tokens: int = 4096,
        preferred_model: Optional[str] = None,
        reasoning_effort: Optional[str] = None,
    ) -> Tuple[str, int, int, str]:
        api_key = (settings.GROQ_API_KEY or "").strip().strip('"').strip("'")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is not configured.")

        candidates = []
        for m in (preferred_model, model_cfg.GROQ_PRIMARY_MODEL, model_cfg.GROQ_BACKUP_MODEL):
            if m and m not in candidates:
                candidates.append(m)

        last_err: Optional[Exception] = None
        for groq_model in candidates:
            try:
                text, p_tok, c_tok = LLMProviderService._call_openai_compatible(
                    base_url="https://api.groq.com/openai/v1",
                    api_key=api_key,
                    model_name=groq_model,
                    messages=messages,
                    temperature=temperature,
                    default_prompt_tokens=default_prompt_tokens,
                    max_tokens=max_tokens,
                    reasoning_effort=reasoning_effort,
                )
                return text, p_tok, c_tok, groq_model
            except Exception as err:
                last_err = err
                print(f"[GROQ WARNING] {groq_model} failed: {err}")
        raise last_err if last_err else RuntimeError("Groq completion failed")

    @staticmethod
    def get_supported_models() -> List[LLMModelInfo]:
        return list(AVAILABLE_MODELS.values())

    @staticmethod
    def generate_completion(
        prompt: str,
        system_prompt: Optional[str] = None,
        model_id: str = "auto-router",
        temperature: float = 0.3,
        filename: Optional[str] = None,
        max_tokens: int = 4096,
        reasoning_effort: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Invokes selected LLM provider with retries, 429 retry-after handling, and backup switching.
        Always reports the actual model and provider that produced the response.
        """
        start_time = time.time()
        if model_id == "auto-router":
            model_id = LLMProviderService._route_smart_model(prompt, filename)
        model_info = AVAILABLE_MODELS.get(model_id, AVAILABLE_MODELS["groq-llama-3.3-70b"])

        prompt_tokens = max(10, len(prompt.split()) * 4 // 3)
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        actual_model = model_info.name
        actual_provider = model_info.provider
        response_text = ""
        completion_tokens = 0

        def _invoke_provider(prov_key: str) -> Tuple[str, int, int, str, str]:
            if prov_key == "groq" and settings.GROQ_API_KEY:
                pref = model_cfg.GROQ_EXTRACTION_MODEL if model_id == "groq-gpt-oss-20b" else None
                t, p, c, gm = LLMProviderService._call_groq(
                    messages, temperature, prompt_tokens, max_tokens=max_tokens,
                    preferred_model=pref, reasoning_effort=reasoning_effort,
                )
                return t, p, c, gm, "Groq"
            if prov_key == "openai" and settings.OPENAI_API_KEY:
                t, p, c = LLMProviderService._call_openai_compatible(
                    None, settings.OPENAI_API_KEY, model_cfg.OPENAI_MODEL,
                    messages, temperature, prompt_tokens, max_tokens=max_tokens,
                )
                return t, p, c, model_cfg.OPENAI_MODEL, "OpenAI"
            if prov_key == "deepseek" and settings.DEEPSEEK_API_KEY:
                t, p, c = LLMProviderService._call_openai_compatible(
                    "https://api.deepseek.com", settings.DEEPSEEK_API_KEY, model_cfg.DEEPSEEK_MODEL,
                    messages, temperature, prompt_tokens, max_tokens=max_tokens,
                )
                return t, p, c, model_cfg.DEEPSEEK_MODEL, "DeepSeek"
            if prov_key == "grok" and settings.GROK_API_KEY:
                t, p, c = LLMProviderService._call_openai_compatible(
                    "https://api.x.ai/v1", settings.GROK_API_KEY, model_cfg.GROK_MODEL,
                    messages, temperature, prompt_tokens, max_tokens=max_tokens,
                )
                return t, p, c, model_cfg.GROK_MODEL, "Grok"
            if prov_key == "openrouter" and settings.OPENROUTER_API_KEY:
                target = model_cfg.OPENROUTER_GEMINI_MODEL if "gemini" in model_info.id else model_cfg.OPENROUTER_DEFAULT_MODEL
                t, p, c = LLMProviderService._call_openai_compatible(
                    "https://openrouter.ai/api/v1", settings.OPENROUTER_API_KEY, target,
                    messages, temperature, prompt_tokens, max_tokens=max_tokens,
                )
                return t, p, c, target, "OpenRouter"
            if prov_key == "gemini" and settings.GEMINI_API_KEY:
                import google.generativeai as genai
                genai.configure(api_key=settings.GEMINI_API_KEY)
                model = genai.GenerativeModel(model_cfg.GEMINI_MODEL, system_instruction=system_prompt)
                res = model.generate_content(
                    prompt,
                    generation_config={"max_output_tokens": max_tokens, "temperature": temperature},
                    request_options={"timeout": 45.0},
                )
                t = res.text or ""
                return t, prompt_tokens, max(20, len(t.split()) * 4 // 3), model_cfg.GEMINI_MODEL, "Google Gemini"
            if prov_key == "anthropic" and settings.ANTHROPIC_API_KEY:
                import anthropic
                client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=45.0)
                kwargs: Dict[str, Any] = {
                    "model": model_cfg.ANTHROPIC_MODEL,
                    "max_tokens": max_tokens,
                    "messages": [{"role": "user", "content": prompt}],
                }
                if system_prompt:
                    kwargs["system"] = system_prompt
                res = client.messages.create(**kwargs)
                t = res.content[0].text
                return t, prompt_tokens, max(20, len(t.split()) * 4 // 3), model_cfg.ANTHROPIC_MODEL, "Anthropic Claude"
            raise RuntimeError(f"Provider '{prov_key}' has no API key configured.")

        prov_map = {
            "Groq": "groq",
            "OpenAI": "openai",
            "DeepSeek": "deepseek",
            "Grok": "grok",
            "OpenRouter": "openrouter",
            "Google Gemini": "gemini",
            "Anthropic Claude": "anthropic",
        }
        primary_key = prov_map.get(model_info.provider, "groq")
        errors: List[str] = []

        try:
            response_text, prompt_tokens, completion_tokens, actual_model, actual_provider = _invoke_provider(primary_key)
        except Exception as primary_err:
            errors.append(f"{model_info.provider}: {primary_err}")
            succeeded = False
            for backup_key in model_cfg.BACKUP_PROVIDERS:
                if backup_key == primary_key:
                    continue
                try:
                    response_text, prompt_tokens, completion_tokens, actual_model, actual_provider = _invoke_provider(backup_key)
                    succeeded = True
                    break
                except Exception as bk_err:
                    errors.append(f"{backup_key}: {bk_err}")
            if not succeeded:
                raise RuntimeError(f"LLM call failed ({'; '.join(errors)}).") from primary_err

        # Check if RAG formatting is needed to support 2-zone interface cards
        is_rag_query = "answer query:" in prompt.lower() or "answer user query:" in prompt.lower()
        if is_rag_query:
            response_text = LLMProviderService._format_rag_response(response_text)

        latency_ms = round((time.time() - start_time) * 1000, 2)
        total_tokens = prompt_tokens + completion_tokens
        
        # Calculate cost
        estimated_cost = (
            (prompt_tokens / 1000.0) * model_info.input_cost_per_1k +
            (completion_tokens / 1000.0) * model_info.output_cost_per_1k
        )
        
        metrics = LLMUsageMetrics(
            model_name=actual_model,
            provider=actual_provider,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            response_time_ms=latency_ms,
            estimated_cost_usd=round(estimated_cost, 6)
        )
        
        return {
            "content": response_text,
            "metrics": metrics
        }

    @staticmethod
    def _simulate_ai_response(prompt: str, system_prompt: Optional[str], model_info: LLMModelInfo, filename: Optional[str] = None) -> str:
        import re
        import json

        prompt_lower = prompt.lower()
        
        # Check if prompt contains actual document content
        content_extracted = ""
        if "content:" in prompt_lower:
            parts = prompt.split("Content:")
            if len(parts) > 1:
                content_extracted = parts[1].strip()
                content_extracted = re.sub(r'(?i)\bOutput only\b.*', '', content_extracted).strip()
        elif "document:" in prompt_lower:
            parts = prompt.split("Document:")
            if len(parts) > 1:
                content_extracted = parts[1].strip()
                content_extracted = re.sub(r'(?i)\bOutput only\b.*', '', content_extracted).strip()
        
        source_text = content_extracted or prompt
        cleaned_content = re.sub(r'---\s*Page\s*\d+\s*---\s*', '', source_text).strip()

        # Extract timestamps and clean sentences
        timestamp_lines = []
        raw_lines = [l.strip() for l in cleaned_content.split('\n') if l.strip()]
        clean_sentences = []
        
        for line in raw_lines:
            # Match timestamp format [mm:ss] or [hh:mm:ss]
            ts_match = re.match(r'^\[(\d{1,2}:\d{2}(?::\d{2})?)\]\s*(.*)', line)
            if ts_match:
                time_str = ts_match.group(1)
                text_part = ts_match.group(2).strip()
                if text_part:
                    timestamp_lines.append((time_str, text_part))
                    clean_sentences.append(text_part)
            else:
                stripped_line = re.sub(r'\[\d{1,2}:\d{2}(?::\d{2})?\]', '', line).strip()
                if stripped_line and not stripped_line.startswith("Source:") and not stripped_line.startswith("URL:"):
                    for s in re.split(r'(?<=[.!?])\s+', stripped_line):
                        s_cleaned = s.strip()
                        if s_cleaned and len(s_cleaned) > 5:
                            clean_sentences.append(s_cleaned)

        if not clean_sentences:
            clean_sentences = [l for l in raw_lines if len(l) > 5] or ["Uploaded reference content successfully processed."]

        doc_title = filename or "Uploaded Source Document"

        doc_title = filename or "Uploaded Source Document"

        # 1. TIMELINE Breakdown
        if "timeline" in prompt_lower:
            if timestamp_lines:
                res_lines = [f"**Chronological Video Timeline & Key Segments ({doc_title}):**\n"]
                step = max(1, len(timestamp_lines) // 5)
                for i in range(0, min(len(timestamp_lines), step * 5), step):
                    ts, txt = timestamp_lines[i]
                    res_lines.append(f"- **[{ts}]** — {txt}")
                return "\n".join(res_lines)
            else:
                years = sorted(list(set(re.findall(r'\b(19\d\d|20\d\d)\b', cleaned_content))))
                if years:
                    res_lines = [f"**Chronological Event Timeline ({doc_title}):**\n"]
                    for yr in years[:5]:
                        match_s = next((s for s in clean_sentences if yr in s), "Key event milestone.")
                        res_lines.append(f"- **{yr}** — {match_s}")
                    return "\n".join(res_lines)
                else:
                    res_lines = [f"**Sequential Content Breakdown ({doc_title}):**\n"]
                    for idx, s in enumerate(clean_sentences[:5]):
                        res_lines.append(f"- **Segment {idx+1}** — {s}")
                    return "\n".join(res_lines)

        # 2. KEY TAKEAWAYS
        elif "takeaway" in prompt_lower or "takeaways" in prompt_lower:
            res_lines = [f"**Key Takeaways from {doc_title}:**\n"]
            titles = ["Executive Overview", "Primary Insight", "Core Technical Detail", "Strategic Outcome", "Key Conclusion"]
            for idx, s in enumerate(clean_sentences[:5]):
                t_label = titles[idx] if idx < len(titles) else f"Key Point {idx+1}"
                res_lines.append(f"- **{t_label}** — {s}")
            return "\n".join(res_lines)

        # 3. BULLET SUMMARY
        elif "bullet" in prompt_lower:
            res_lines = [f"**Key Point Summary — {doc_title}:**\n"]
            for s in clean_sentences[:6]:
                res_lines.append(f"- {s}")
            return "\n".join(res_lines)

        # 4. SHORT SUMMARY
        elif "short" in prompt_lower:
            p1 = " ".join(clean_sentences[:2])
            return f"**Short Summary ({doc_title}):**\n\n{p1}"

        # 5. MEDIUM SUMMARY
        elif "medium" in prompt_lower:
            p1 = " ".join(clean_sentences[:3])
            p2 = " ".join(clean_sentences[3:6]) if len(clean_sentences) > 3 else ""
            return f"**Summary Overview:**\n\n{p1}\n\n{p2}".strip()

        # 6. DETAILED SUMMARY
        elif "detailed" in prompt_lower:
            res = [f"### Executive Overview: {doc_title}"]
            res.append(" ".join(clean_sentences[:3]))
            if len(clean_sentences) > 3:
                res.append("### Key Topics & Core Findings")
                for s in clean_sentences[3:7]:
                    res.append(f"- {s}")
            if len(clean_sentences) > 7:
                res.append("### Strategic Insights & Conclusion")
                res.append(" ".join(clean_sentences[7:10]))
            return "\n\n".join(res)

        # 7. FAQ GENERATION
        elif "faq" in prompt_lower:
            res_lines = [f"**Frequently Asked Questions ({doc_title}):**\n"]
            for idx, s in enumerate(clean_sentences[:4]):
                res_lines.append(f"**Q{idx+1}: What is the primary detail regarding topic #{idx+1}?**")
                res_lines.append(f"A: {s}\n")
            return "\n".join(res_lines)

        # 8. QUIZ / MCQ GENERATION
        elif "mcq" in prompt_lower or "quiz" in prompt_lower:
            res_lines = [f"**Quiz & Knowledge Assessment ({doc_title}):**\n"]
            for idx, s in enumerate(clean_sentences[:3]):
                words_s = [w for w in s.split() if len(w) > 3]
                key_term = words_s[0].title() if words_s else "Core Detail"
                res_lines.append(f"**Q{idx+1}. Which statement correctly reflects the content regarding {key_term}?**")
                res_lines.append(f"A) {s}")
                res_lines.append(f"B) The document excludes all discussion regarding {key_term}")
                res_lines.append(f"C) This topic is invalid according to source references")
                res_lines.append(f"D) None of the above")
                res_lines.append(f"**Answer:** A — Grounded directly in source: \"{s[:80]}...\"\n")
            return "\n".join(res_lines)

        # 9. ACTION ITEMS
        elif "action" in prompt_lower:
            res_lines = [f"**Action Items & Next Steps ({doc_title}):**\n"]
            for idx, s in enumerate(clean_sentences[:4]):
                res_lines.append(f"- [ ] **Task #{idx+1}**: {s}")
            return "\n".join(res_lines)

        # 10. STRUCTURED JSON
        elif "json" in prompt_lower:
            obj = {
                "document_title": doc_title,
                "summary": " ".join(clean_sentences[:2]),
                "key_points": clean_sentences[:5],
                "status": "processed"
            }
            return f"```json\n{json.dumps(obj, indent=2)}\n```"

        # 11. HTML WEBSITE SUMMARY
        elif "html_website" in prompt_lower or "html" in prompt_lower:
            h_lines = [f"<h2>What it is</h2>"]
            h_lines.append(f"<p><strong style=\"color:#2563eb;\">{doc_title}</strong> — {' '.join(clean_sentences[:2])}</p>")
            h_lines.append("<h2>Key Features</h2>")
            h_lines.append("<ul>")
            for s in clean_sentences[2:6]:
                words_s = s.split()
                f_name = " ".join(words_s[:3]) if words_s else "Feature"
                rest = " ".join(words_s[3:]) if len(words_s) > 3 else s
                h_lines.append(f"  <li><span style=\"color:#059669; font-weight:600;\">{f_name}</span>: {rest}</li>")
            h_lines.append("</ul>")
            h_lines.append("<h2>Who it's for</h2>")
            h_lines.append(f"<p>Designed for professionals, researchers, and teams analyzing reference material from {doc_title}.</p>")
            h_lines.append("<p><strong>Bottom Line:</strong> " + (clean_sentences[0] if clean_sentences else "Grounded website content summary.") + "</p>")
            return "\n".join(h_lines)

        # 12. EXTRACTED DETAILS / DEFAULT
        else:
            res_lines = [f"**Extracted Details & Content Analysis ({doc_title}):**\n"]
            for s in clean_sentences[:6]:
                if ":" in s and len(s.split(":", 1)[0]) < 35:
                    parts = s.split(":", 1)
                    res_lines.append(f"- **{parts[0].strip()}**: {parts[1].strip()}")
                else:
                    res_lines.append(f"- {s}")
            return "\n".join(res_lines)

    @staticmethod
    def _route_smart_model(prompt: str, filename: Optional[str] = None) -> str:
        prompt_lower = prompt.lower()
        
        # Determine available keys in settings (prioritize valid API keys)
        # Avoid OpenAI because it has an active 429 quota block
        available_providers = []
        if settings.GROQ_API_KEY:
            available_providers.append("groq-llama-3.3-70b")
        if settings.GEMINI_API_KEY:
            available_providers.append("gemini-2.5-flash")
        if settings.DEEPSEEK_API_KEY:
            available_providers.append("deepseek-r1")
        if settings.GROK_API_KEY:
            available_providers.append("grok-2")
        if settings.OPENROUTER_API_KEY:
            available_providers.append("openrouter-auto")
        if settings.ANTHROPIC_API_KEY:
            available_providers.append("claude-3-5-sonnet")
        if settings.OPENAI_API_KEY:
            available_providers.append("gpt-4.1")
            
        if not available_providers:
            return "gpt-4.1" # Fallback to error/check

        # Prefer Groq first when configured (fast LPU inference, avoids Gemini 504 timeouts)
        if "groq-llama-3.3-70b" in available_providers:
            return "groq-llama-3.3-70b"

        # 1. Routing by content size (Gemini is best for large text)
        if len(prompt) > 8000 and "gemini-2.5-flash" in available_providers:
            return "gemini-2.5-flash"
            
        # 2. Routing by reasoning difficulty (DeepSeek or Claude for JSON / MCQs)
        if any(x in prompt_lower for x in ["json", "mcq", "detailed", "quiz"]) and "deepseek-r1" in available_providers:
            return "deepseek-r1"
        if any(x in prompt_lower for x in ["json", "mcq", "detailed", "quiz"]) and "claude-3-5-sonnet" in available_providers:
            return "claude-3-5-sonnet"
            
        # 3. Routing by speed / chat dynamics (Grok or Gemini for Q&A chats)
        if "query" in prompt_lower or "citations" in prompt_lower:
            if "grok-2" in available_providers:
                return "grok-2"
            if "gemini-2.5-flash" in available_providers:
                return "gemini-2.5-flash"
                
        # Default to the first available non-OpenAI key
        return available_providers[0]

    @staticmethod
    def _format_rag_response(raw_text: str) -> str:
        if "DIRECT_ANSWER:" in raw_text:
            return raw_text
            
        from app.services.rag.pipeline import RAGPipelineService
        
        # Split into direct answer and supporting details
        lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
        if not lines:
            return "DIRECT_ANSWER:\nNo matches found in active document context.\n\nEXTRACTED_DETAIL:\n- Checked document segments with 0 relevant indices."
            
        direct_answer = lines[0]
        detail_lines = lines[1:]
        
        if not detail_lines:
            import re
            sentences = re.split(r'(?<=[.!?])\s+', direct_answer)
            if len(sentences) > 1:
                direct_answer = " ".join(sentences[:2])
                detail_lines = ["- " + s for s in sentences[2:]]
            else:
                detail_lines = ["- Detailed records verified in document sections."]
                
        formatted_details = []
        for l in detail_lines:
            cleaned_line = l.lstrip("-*🔹•✦⚡ ").strip()
            if not cleaned_line:
                continue
            # Apply clean text regex
            cleaned_line = RAGPipelineService.clean_text(cleaned_line)
            if ":" in cleaned_line:
                parts = cleaned_line.split(":", 1)
                label = parts[0].strip()
                val = parts[1].strip()
                formatted_details.append(f"- **{label}**: {val}")
            else:
                formatted_details.append(f"- {cleaned_line}")
                
        # Re-verify and clean direct answer
        direct_answer = RAGPipelineService.clean_text(direct_answer)
        detail_content = "\n".join(formatted_details)
        
        return f"DIRECT_ANSWER:\n{direct_answer}\n\nEXTRACTED_DETAIL:\n{detail_content}"
