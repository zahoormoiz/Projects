"""Embedding encoder wrapper with SentenceTransformers and deterministic offline fallback."""
from __future__ import annotations

import hashlib
import logging
import re
from typing import Iterable

import numpy as np
from flask import current_app

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)


class EmbeddingService:
    """Encodes legal texts and queries into L2-normalized dense vectors."""

    _cached_models: dict[str, object] = {}

    def __init__(
        self,
        model_name: str | None = None,
        enable_transformers: bool | None = None,
        fallback_dim: int = 384,
    ) -> None:
        if model_name is None:
            try:
                model_name = current_app.config.get(
                    "EMBEDDING_MODEL_NAME",
                    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                )
            except RuntimeError:
                model_name = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        if enable_transformers is None:
            try:
                enable_transformers = bool(
                    current_app.config.get("ENABLE_LOCAL_TRANSFORMERS", True)
                )
            except RuntimeError:
                enable_transformers = True

        self.model_name = model_name
        self.enable_transformers = enable_transformers
        self.fallback_dim = fallback_dim
        self.active_backend = "deterministic_hash_dense"

    def _get_sentence_transformer(self):
        if not self.enable_transformers:
            return None
        if self.model_name in self._cached_models:
            return self._cached_models[self.model_name]
        try:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(self.model_name, local_files_only=False)
            self._cached_models[self.model_name] = model
            return model
        except Exception as exc:
            logger.warning(
                "SentenceTransformer '%s' unavailable (%s); using deterministic multilingual hash embeddings.",
                self.model_name,
                exc.__class__.__name__,
            )
            self._cached_models[self.model_name] = None
            return None

    def encode(self, texts: Iterable[str]) -> np.ndarray:
        """Encode a sequence of texts into float32 L2-normalized matrix (N, D)."""
        text_list = [str(t or "") for t in texts]
        if not text_list:
            return np.zeros((0, self.fallback_dim), dtype=np.float32)

        model = self._get_sentence_transformer()
        if model is not None:
            try:
                vecs = model.encode(
                    text_list,
                    convert_to_numpy=True,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
                self.active_backend = f"sentence_transformer:{self.model_name}"
                return vecs.astype(np.float32)
            except Exception as exc:
                logger.warning(
                    "SentenceTransformer encode failed (%s); falling back to hash embeddings.",
                    exc.__class__.__name__,
                )

        self.active_backend = "deterministic_hash_dense"
        return self._encode_hash_dense(text_list)

    def _encode_hash_dense(self, texts: list[str]) -> np.ndarray:
        """Deterministic feature-hashed word + char-trigram dense vector (works offline & multilingual)."""
        mat = np.zeros((len(texts), self.fallback_dim), dtype=np.float32)
        for row_idx, text in enumerate(texts):
            lowered = text.lower()
            tokens = _TOKEN_RE.findall(lowered)
            for tok in tokens:
                digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
                idx = int.from_bytes(digest[:4], "little") % self.fallback_dim
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                mat[row_idx, idx] += sign * 1.5

                # Character trigrams help fuzzy/Roman-Urdu spelling matches
                padded = f"^{tok}$"
                for i in range(max(0, len(padded) - 2)):
                    tri = padded[i : i + 3]
                    tdig = hashlib.blake2b(tri.encode("utf-8"), digest_size=8).digest()
                    tidx = int.from_bytes(tdig[:4], "little") % self.fallback_dim
                    tsign = 1.0 if (tdig[4] & 1) == 0 else -1.0
                    mat[row_idx, tidx] += tsign * 0.4

            norm = float(np.linalg.norm(mat[row_idx]))
            if norm > 0:
                mat[row_idx] /= norm
        return mat
