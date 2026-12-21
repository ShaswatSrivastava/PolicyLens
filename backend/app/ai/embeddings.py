"""Multilingual embedding provider supporting Hindi and English."""

import hashlib
import logging
import math
import os
import re
from functools import lru_cache
from typing import List

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class MultilingualEmbedder:
    """Wraps SentenceTransformer multilingual model with resilient error handling."""

    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model = None
        self._load_attempted = False
        self.using_fallback = False

    def _ensure_loaded(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True

        # Low-memory mode (auto-enabled on Render 512MB free tier unless overridden)
        use_lightweight = os.getenv("LIGHTWEIGHT_EMBEDDINGS", "").lower() in ("1", "true", "yes") or (
            os.getenv("RENDER", "").lower() == "true"
            and os.getenv("FORCE_TORCH_EMBEDDINGS", "").lower() not in ("1", "true", "yes")
        )
        if use_lightweight:
            logger.info("Using lightweight multilingual n-gram embeddings (low-memory mode).")
            self._model = None
            self.using_fallback = True
            return

        try:
            from sentence_transformers import SentenceTransformer

            try:
                self._model = SentenceTransformer(self.model_name, local_files_only=True)
            except Exception:
                self._model = SentenceTransformer(self.model_name)
            self.using_fallback = False
            logger.info("Loaded multilingual embedding model: %s", self.model_name)
        except Exception as exc:
            logger.warning(
                "Could not load SentenceTransformer '%s' (%s). "
                "Using deterministic character-ngram fallback embeddings for local/offline mode.",
                self.model_name,
                exc,
            )
            self._model = None
            self.using_fallback = True

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate normalized dense vectors for a batch of texts."""
        if not texts:
            return []
        self._ensure_loaded()
        if self._model is not None:
            vectors = self._model.encode(texts, normalize_embeddings=True)
            return [vec.tolist() for vec in vectors]
        return [self._fallback_embed(text) for text in texts]

    def embed_query(self, text: str) -> List[float]:
        """Generate a normalized dense vector for a single query."""
        return self.embed_texts([text])[0]

    @staticmethod
    def _fallback_embed(text: str, dims: int = 384) -> List[float]:
        """Deterministic multilingual character n-gram hashing fallback (only if model unavailable)."""
        vec = [0.0] * dims
        cleaned = re.sub(r"\s+", " ", (text or "").strip().lower())
        if not cleaned:
            return vec
        tokens = cleaned.split(" ")
        features = list(tokens)
        for token in tokens:
            for n in (2, 3):
                for i in range(max(0, len(token) - n + 1)):
                    features.append(token[i : i + n])
        for feat in features:
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % dims
            sign = 1.0 if (digest[4] % 2 == 0) else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec


@lru_cache
def get_embedder() -> MultilingualEmbedder:
    """Singleton multilingual embedder."""
    settings = get_settings()
    return MultilingualEmbedder(settings.EMBEDDING_MODEL)
