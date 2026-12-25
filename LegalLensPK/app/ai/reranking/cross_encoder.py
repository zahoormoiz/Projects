"""Cross-Encoder reranker with deterministic heuristic fallback when offline."""
from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

from flask import current_app

if TYPE_CHECKING:
    from app.ai.retrieval.bm25_retriever import RetrievalCandidate

logger = logging.getLogger(__name__)
_WORD_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)


class CrossEncoderReranker:
    """Reorders hybrid retrieval candidates for higher precision in top 5-8 passages."""

    _cached_models: dict[str, object] = {}

    def __init__(
        self,
        model_name: str | None = None,
        enable_transformers: bool | None = None,
    ) -> None:
        if model_name is None:
            try:
                model_name = current_app.config.get(
                    "CROSS_ENCODER_MODEL_NAME",
                    "cross-encoder/ms-marco-MiniLM-L-6-v2",
                )
            except RuntimeError:
                model_name = "cross-encoder/ms-marco-MiniLM-L-6-v2"
        if enable_transformers is None:
            try:
                enable_transformers = bool(
                    current_app.config.get("ENABLE_LOCAL_TRANSFORMERS", True)
                )
            except RuntimeError:
                enable_transformers = True

        self.model_name = model_name
        self.enable_transformers = enable_transformers

    def _get_model(self):
        if not self.enable_transformers:
            return None
        if self.model_name in self._cached_models:
            return self._cached_models[self.model_name]
        try:
            from sentence_transformers import CrossEncoder

            model = CrossEncoder(self.model_name)
            self._cached_models[self.model_name] = model
            return model
        except Exception as exc:
            logger.warning(
                "CrossEncoder '%s' unavailable (%s); using hybrid lexical-semantic reranker.",
                self.model_name,
                exc.__class__.__name__,
            )
            self._cached_models[self.model_name] = None
            return None

    def rerank(
        self,
        query: str,
        candidates: list[RetrievalCandidate],
        top_k: int = 6,
        section_hints: list[str] | None = None,
    ) -> list[RetrievalCandidate]:
        if not candidates:
            return []

        hints = {h.lower() for h in (section_hints or [])}
        model = self._get_model()

        if model is not None:
            try:
                pairs = [
                    (
                        query,
                        f"{c.act_title} Section {c.section_number}: {c.section_title}. {c.chunk_text}",
                    )
                    for c in candidates
                ]
                raw_scores = model.predict(pairs)
                for cand, score in zip(candidates, raw_scores):
                    # Sigmoid squash to [0, 1] + section hint boost
                    sig = 1.0 / (1.0 + pow(2.718281828, -float(score)))
                    hint_boost = 0.2 if cand.section_number.lower() in hints else 0.0
                    cand.rerank_score = min(1.0, sig + hint_boost)
                    cand.final_score = cand.rerank_score
                candidates.sort(key=lambda c: c.final_score, reverse=True)
                return candidates[:top_k]
            except Exception as exc:
                logger.warning("CrossEncoder prediction failed (%s); falling back.", exc)

        # Deterministic precision reranker combining absolute RRF, token overlap, title overlap, dense sim, and section hints.
        q_tokens = {w.lower() for w in _WORD_RE.findall(query) if len(w) > 2}

        for cand in candidates:
            doc_tokens = {
                w.lower()
                for w in _WORD_RE.findall(
                    f"{cand.act_title} {cand.section_title} {cand.chunk_text}"
                )
                if len(w) > 2
            }
            title_tokens = {
                w.lower()
                for w in _WORD_RE.findall(f"{cand.act_title} {cand.section_title}")
                if len(w) > 2
            }
            overlap = len(q_tokens & doc_tokens) / max(1, len(q_tokens))
            title_overlap = len(q_tokens & title_tokens) / max(1, len(q_tokens))
            # Absolute RRF scaling: rank 1 in both lists gives ~2/61 = 0.0328 -> ~0.98
            rrf_abs = min(1.0, cand.rrf_score * 30.0)
            bm25_conf = min(1.0, cand.bm25_score / 12.0)
            dense_conf = min(1.0, cand.dense_score)
            hint_boost = 0.25 if cand.section_number.lower() in hints else 0.0

            # Penalize candidates with negligible lexical & dense support (out-of-scope protection)
            raw_score = (
                (0.28 * rrf_abs)
                + (0.28 * overlap)
                + (0.20 * title_overlap)
                + (0.14 * bm25_conf)
                + (0.10 * dense_conf)
                + hint_boost
            )
            if overlap < 0.12 and cand.bm25_score < 3.0 and cand.dense_score < 0.30:
                raw_score *= 0.35

            cand.rerank_score = round(min(1.0, raw_score), 4)
            cand.final_score = cand.rerank_score

        candidates.sort(key=lambda c: c.final_score, reverse=True)
        return candidates[:top_k]
