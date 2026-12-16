import re
from typing import List, Dict, Any, Optional
import math

class RAGPipelineService:
    @staticmethod
    def clean_text(text: str) -> str:
        """Removes unwanted control characters, ligatures, symbols, and excessive whitespace."""
        text = re.sub(r'<script.*?>.*?</script>', '', text, flags=re.DOTALL)
        text = re.sub(r'<style.*?>.*?</style>', '', text, flags=re.DOTALL)
        
        # Remove contact-icon font artifacts and stray web/mobile glyph codes
        icon_patterns = [
            r'envel\S*', r'phone\S*', r'linkedin\S*', r'github\S*', r'laptop\S*', r'mail\S*',
            r'♂', r'♀', r'■', r'•', r'🔹', r'✦', r'⚡', r'-alt', r'\+alt'
        ]
        for pat in icon_patterns:
            text = re.sub(pat, ' ', text, flags=re.IGNORECASE)
            
        # Fix duplicate URL prefixes
        text = re.sub(r'linkedinlinkedin', 'linkedin', text, flags=re.IGNORECASE)
        text = re.sub(r'githubgithub', 'github', text, flags=re.IGNORECASE)
        
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    @staticmethod
    def split_into_chunks(text: str, chunk_size: int = 800, overlap: int = 150) -> List[Dict[str, Any]]:
        """Splits document text into clean, overlapping character chunks."""
        cleaned = RAGPipelineService.clean_text(text)
        chunks = []
        start = 0
        text_len = len(cleaned)
        chunk_idx = 0

        while start < text_len:
            end = min(start + chunk_size, text_len)
            chunk_content = cleaned[start:end]
            
            # Simple heuristic for page numbers / timestamp tracking
            approx_page = (start // 2000) + 1
            approx_timestamp = round(start / 50.0, 1)

            chunks.append({
                "chunk_index": chunk_idx,
                "content": chunk_content,
                "page_number": approx_page,
                "timestamp_seconds": approx_timestamp
            })

            chunk_idx += 1
            start += (chunk_size - overlap)

        return chunks

    @staticmethod
    def generate_dummy_embedding(text: str, dim: int = 1536) -> List[float]:
        """Generates a normalized deterministic vector representation for text chunks when OpenAI key is absent."""
        seed = sum(ord(c) for c in text)
        vec = []
        for i in range(dim):
            val = math.sin(seed + i)
            vec.append(val)
        norm = math.sqrt(sum(x*x for x in vec))
        return [x / norm for x in vec]

    @staticmethod
    def retrieve_relevant_chunks(
        chunks: List[Dict[str, Any]],
        query: str,
        top_k: int = 4
    ) -> List[Dict[str, Any]]:
        """Retrieves top-k relevant chunks using Okapi BM25 ranking."""
        if not chunks:
            return []

        tokenize = lambda txt: re.findall(r"[a-z0-9]+", (txt or "").lower())
        q_tokens = tokenize(query)
        if not q_tokens:
            return chunks[:top_k]

        doc_tokens = [tokenize(c.get("content", "")) for c in chunks]
        n_docs = len(doc_tokens)
        avgdl = sum(len(d) for d in doc_tokens) / max(1, n_docs)

        df: Dict[str, int] = {}
        for tokens in doc_tokens:
            for t in set(tokens):
                df[t] = df.get(t, 0) + 1

        k1 = 1.5
        b = 0.75
        scored_chunks = []

        for chunk, tokens in zip(chunks, doc_tokens):
            dl = len(tokens)
            tf: Dict[str, int] = {}
            for t in tokens:
                tf[t] = tf.get(t, 0) + 1

            score = 0.0
            for qt in q_tokens:
                if qt not in tf:
                    continue
                n_q = df.get(qt, 0)
                idf = math.log((n_docs - n_q + 0.5) / (n_q + 0.5) + 1.0)
                freq = tf[qt]
                denom = freq + k1 * (1.0 - b + b * (dl / max(1.0, avgdl)))
                score += idf * ((freq * (k1 + 1.0)) / max(1e-9, denom))

            scored_chunks.append((score, chunk))

        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        return [chunk for _, chunk in scored_chunks[:top_k]]
