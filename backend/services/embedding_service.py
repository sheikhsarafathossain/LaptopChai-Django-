"""
Embedding Service Singleton.
Loads and caches the SentenceTransformer model for encoding queries and laptop specifications.
"""

import threading
import numpy as np
from typing import List, Union

_lock = threading.RLock()
_embed_model = None


def get_embedding_model(model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
    """Thread-safe singleton getter for the SentenceTransformer embedding model."""
    global _embed_model
    if _embed_model is None:
        with _lock:
            if _embed_model is None:
                from sentence_transformers import SentenceTransformer
                print(f"[EmbeddingService] Loading SentenceTransformer: {model_name}...")
                _embed_model = SentenceTransformer(model_name)
                print("[EmbeddingService] Model loaded successfully.")
    return _embed_model


def encode_texts(texts: Union[str, List[str]], normalize: bool = True) -> np.ndarray:
    """Encode string or list of strings into float32 normalized embeddings."""
    if isinstance(texts, str):
        texts = [texts]
    model = get_embedding_model()
    embeddings = model.encode(texts, normalize_embeddings=normalize, show_progress_bar=False)
    return np.asarray(embeddings, dtype="float32")
