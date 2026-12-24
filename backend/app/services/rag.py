"""Retrieval service for the SNR Electronics knowledge base.

The index is generated locally by backend/scripts/ingest_rag.py.
It uses Gemini embeddings and a small JSON file, so no separate vector DB is
required for the current single-document knowledge base.
"""
import json
import logging
import math
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from app.core.config import settings

logger = logging.getLogger(__name__)

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class SNRRAGService:
    def __init__(self) -> None:
        self._client = None
        self._cached_chunks: list[dict[str, Any]] | None = None
        self._cached_mtime: float | None = None

    def _index_path(self) -> Path:
        configured_path = Path(settings.RAG_INDEX_PATH)
        if configured_path.is_absolute():
            return configured_path
        return REPOSITORY_ROOT / configured_path

    def _get_client(self):
        if not settings.GOOGLE_API_KEY:
            raise RuntimeError("GOOGLE_API_KEY is not configured")
        if self._client is None:
            self._client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        return self._client

    def _load_chunks(self) -> list[dict[str, Any]]:
        index_path = self._index_path()
        if not index_path.exists():
            logger.warning(
                "SNR RAG index not found at %s. Run backend/scripts/ingest_rag.py.",
                index_path,
            )
            return []

        modified_time = index_path.stat().st_mtime
        if self._cached_chunks is not None and self._cached_mtime == modified_time:
            return self._cached_chunks

        payload = json.loads(index_path.read_text(encoding="utf-8"))
        chunks = payload.get("chunks", [])
        if not isinstance(chunks, list):
            raise ValueError("The SNR RAG index has an invalid 'chunks' value.")

        self._cached_chunks = chunks
        self._cached_mtime = modified_time
        return chunks

    @staticmethod
    def _cosine_similarity(left: list[float], right: list[float]) -> float:
        if not left or len(left) != len(right):
            return -1.0

        dot_product = sum(a * b for a, b in zip(left, right))
        left_norm = math.sqrt(sum(value * value for value in left))
        right_norm = math.sqrt(sum(value * value for value in right))

        if left_norm == 0 or right_norm == 0:
            return -1.0
        return dot_product / (left_norm * right_norm)

    def _embed_query(self, question: str) -> list[float]:
        response = self._get_client().models.embed_content(
            model=settings.RAG_EMBEDDING_MODEL,
            contents=question,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_QUERY",
                output_dimensionality=settings.RAG_EMBEDDING_DIMENSIONS,
            ),
        )

        if not response.embeddings:
            raise RuntimeError("Gemini returned no query embedding.")
        return list(response.embeddings[0].values)

    def retrieve(self, question: str) -> list[dict[str, Any]]:
        """Return the most relevant SNR knowledge chunks for a question."""
        if not settings.RAG_ENABLED or not question.strip():
            return []

        try:
            chunks = self._load_chunks()
            if not chunks:
                return []

            query_embedding = self._embed_query(question)
            scored_chunks: list[dict[str, Any]] = []

            for chunk in chunks:
                embedding = chunk.get("embedding")
                content = chunk.get("text")
                if not isinstance(embedding, list) or not isinstance(content, str):
                    continue

                score = self._cosine_similarity(query_embedding, embedding)
                if score >= settings.RAG_MIN_SIMILARITY:
                    scored_chunks.append({
                        "text": content,
                        "score": score,
                        "metadata": chunk.get("metadata", {}),
                    })

            scored_chunks.sort(key=lambda item: item["score"], reverse=True)
            return scored_chunks[: settings.RAG_TOP_K]

        except Exception:
            # RAG retrieval should not make the general chat endpoint unavailable.
            # Gemini chat can still answer without retrieved SNR context.
            logger.exception("SNR RAG retrieval failed; continuing without context.")
            return []

    def build_context(self, question: str) -> str:
        matches = self.retrieve(question)
        if not matches:
            return ""

        sections = []
        for number, match in enumerate(matches, start=1):
            metadata = match.get("metadata", {})
            source = metadata.get("source", "SNR Electronics knowledge base")
            review_date = metadata.get("review_date", "not specified")
            urls = metadata.get("source_urls", [])
            source_line = f"Source: {source}; reviewed: {review_date}"
            if urls:
                source_line += "; source URLs: " + ", ".join(urls)

            sections.append(
                f"[Knowledge excerpt {number} | relevance {match['score']:.3f}]\n"
                f"{source_line}\n"
                f"{match['text']}"
            )

        return "\n\n".join(sections)


snr_rag_service = SNRRAGService()
