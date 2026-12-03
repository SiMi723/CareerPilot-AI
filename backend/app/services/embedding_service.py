"""Sentence-Transformers embedding service with dynamic dimension inspection."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from functools import lru_cache
from typing import Sequence

import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)

TOKEN_RE = re.compile(r"[a-z0-9+#.]{2,}")


class EmbeddingService:
    """Generates normalized dense vector embeddings using Sentence Transformers."""

    def __init__(self, model_name: str | None = None, allow_fallback: bool = True) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self.allow_fallback = allow_fallback
        self._model = None
        self._using_fallback = False
        self._dimension: int | None = None
        self._load_attempted = False

    def _ensure_loaded(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True
        try:
            from sentence_transformers import SentenceTransformer

            try:
                self._model = SentenceTransformer(self.model_name, local_files_only=True)
            except Exception:
                self._model = SentenceTransformer(self.model_name)
            dim = (
                self._model.get_embedding_dimension()
                if hasattr(self._model, "get_embedding_dimension")
                else self._model.get_sentence_embedding_dimension()
            )
            if not dim or dim <= 0:
                raise ValueError(f"Invalid embedding dimension {dim} from {self.model_name}")
            self._dimension = int(dim)
            self._using_fallback = False
            logger.info(
                "Loaded SentenceTransformer '%s' (dimension=%d)",
                self.model_name,
                self._dimension,
            )
        except Exception as exc:
            if not self.allow_fallback:
                raise
            settings = get_settings()
            self._dimension = settings.EMBEDDING_DIMENSION or 384
            self._using_fallback = True
            logger.warning(
                "Could not load SentenceTransformer '%s' (%s). "
                "Using deterministic hashing projection fallback (dim=%d).",
                self.model_name,
                exc,
                self._dimension,
            )

    @property
    def dimension(self) -> int:
        self._ensure_loaded()
        assert self._dimension is not None
        return self._dimension

    @property
    def is_fallback(self) -> bool:
        self._ensure_loaded()
        return self._using_fallback

    def embed_text(self, text: str) -> list[float]:
        """Generate a single L2-normalized embedding vector."""
        return self.embed_batch([text])[0]

    def embed_batch(self, texts: Sequence[str], batch_size: int = 32) -> list[list[float]]:
        """Generate L2-normalized embeddings for a batch of texts."""
        if not texts:
            return []
        self._ensure_loaded()
        cleaned = [t.strip() if t and t.strip() else "empty" for t in texts]

        if not self._using_fallback and self._model is not None:
            vectors = self._model.encode(
                cleaned,
                batch_size=batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return [[float(x) for x in vec] for vec in vectors]

        return [self._fallback_hash_embed(text) for text in cleaned]

    def _fallback_hash_embed(self, text: str) -> list[float]:
        """Deterministic n-gram feature hashing fallback when SentenceTransformer is unavailable."""
        dim = self._dimension or 384
        vec = np.zeros(dim, dtype=np.float32)
        tokens = TOKEN_RE.findall(text.lower())
        if not tokens:
            vec[0] = 1.0
            return vec.tolist()

        # Unigrams + bigrams for semantic-like local term co-occurrence
        features = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            weight = 1.0 + (0.25 if "_" in feat else 0.0)
            vec[idx] += sign * weight

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        else:
            vec[0] = 1.0
        return [float(x) for x in vec]

    @staticmethod
    def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
        """Compute cosine similarity clamped to [0.0, 1.0] for relevance scoring."""
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        sim = dot / (norm_a * norm_b)
        return max(0.0, min(1.0, (sim + 1.0) / 2.0 if sim < 0 else sim))


@lru_cache
def get_embedding_service() -> EmbeddingService:
    """Return a singleton embedding service instance."""
    return EmbeddingService()
