"""One shared sentence-embedding model, loaded on first use.

Both retrieval and classification read tickets through this, so a ticket is
turned into numbers the same way in both places.
"""

from functools import lru_cache

import numpy as np

from src import config


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(config.EMBEDDING_MODEL)


def embed(texts: list[str]) -> np.ndarray:
    """Unit-length vectors, one row per text. Empty text is embedded as a space."""
    safe = [t if t and t.strip() else " " for t in texts]
    return _model().encode(safe, normalize_embeddings=True, batch_size=64, show_progress_bar=False)
