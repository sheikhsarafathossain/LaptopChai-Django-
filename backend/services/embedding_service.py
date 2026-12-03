"""
Embedding Service Singleton with Serverless Fallback.
Tier 1: Local SentenceTransformer (all-MiniLM-L6-v2) when installed locally.
Tier 2: Hugging Face Inference API when HF_TOKEN is configured (lightweight for Vercel).
Tier 3: Pure-NumPy semantic centroid projection over cached embeddings (zero-dependency fallback).
"""

import json
import os
import re
import threading
import urllib.request
from typing import Dict, List, Optional, Union

import numpy as np

_lock = threading.RLock()
_embed_model = None
_local_model_unavailable = False
_query_cache: Dict[str, np.ndarray] = {}
_MAX_CACHE_SIZE = 256

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "best", "budget", "by", "cheap",
    "cheapest", "euros", "eur", "for", "from", "good", "great", "in", "is",
    "laptop", "laptops", "less", "me", "more", "my", "need", "of", "on", "or",
    "over", "price", "than", "the", "to", "under", "want", "with", "within",
}

_SYNONYMS = {
    "programming": ["developer", "coding", "16gb", "ssd", "core", "ryzen"],
    "coding": ["programming", "16gb", "ssd", "core", "ryzen"],
    "college": ["student", "ultrabook", "notebook", "lightweight"],
    "student": ["college", "notebook", "ultrabook"],
    "gaming": ["rtx", "gtx", "gaming", "geforce", "radeon"],
    "travel": ["ultrabook", "lightweight", "13.3", "14.0"],
    "traveling": ["ultrabook", "lightweight", "13.3", "14.0"],
    "lightweight": ["ultrabook", "1.2kg", "1.3kg", "1.1kg", "slim"],
    "portable": ["ultrabook", "13.3", "14.0", "slim"],
    "editing": ["rtx", "i7", "i9", "ryzen", "16gb", "32gb", "oled", "retina"],
    "rendering": ["workstation", "rtx", "quadro", "32gb", "i7", "i9"],
    "workstation": ["workstation", "quadro", "32gb", "precision", "zbook"],
    "macbook": ["apple", "macbook", "macos", "retina"],
}


def get_embedding_model(model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
    """Thread-safe singleton getter for the local SentenceTransformer model, if installed."""
    global _embed_model, _local_model_unavailable
    if os.getenv("DISABLE_LOCAL_EMBEDDINGS", "").lower() in ("1", "true", "yes"):
        return None
    if _local_model_unavailable:
        return None
    if _embed_model is None:
        with _lock:
            if _embed_model is None and not _local_model_unavailable:
                try:
                    from sentence_transformers import SentenceTransformer
                    print(f"[EmbeddingService] Loading SentenceTransformer: {model_name}...")
                    _embed_model = SentenceTransformer(model_name)
                    print("[EmbeddingService] Model loaded successfully.")
                except ImportError:
                    _local_model_unavailable = True
                    print("[EmbeddingService] sentence-transformers not installed; using serverless embedding mode.")
                    return None
    return _embed_model


def _l2_normalize(vectors: np.ndarray) -> np.ndarray:
    """L2-normalize a 2D float32 array row-wise."""
    arr = np.asarray(vectors, dtype="float32")
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return (arr / norms).astype("float32")


def _encode_via_hf_api(texts: List[str], hf_token: str) -> Optional[np.ndarray]:
    """Encode texts using Hugging Face Inference API (returns exact all-MiniLM-L6-v2 vectors)."""
    url = (
        "https://router.huggingface.co/hf-inference/models/"
        "sentence-transformers/all-MiniLM-L6-v2/pipeline/feature-extraction"
    )
    payload = json.dumps({"inputs": texts, "options": {"wait_for_model": True}}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {hf_token}",
            "Content-Type": "application/json",
            "User-Agent": "LaptopChai/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        arr = np.asarray(data, dtype="float32")
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        elif arr.ndim == 3:
            arr = arr.mean(axis=1)
        if arr.shape[1] == 384:
            return arr
    except Exception as e:
        print(f"[EmbeddingService] HF Inference API unavailable ({e}); using centroid fallback.")
    return None


def _encode_via_semantic_centroid(texts: List[str]) -> np.ndarray:
    """
    Zero-dependency fallback for serverless environments without torch or HF_TOKEN.
    Projects query tokens onto the precomputed 384-d all-MiniLM-L6-v2 embedding space
    by averaging the normalized vectors of the top lexically matching laptops.
    """
    from .vector_store import get_vector_store

    vs = get_vector_store()
    raw_embeddings = vs.raw_embeddings
    metadatas = vs.all_metadatas

    if raw_embeddings is None or len(raw_embeddings) == 0:
        return _l2_normalize(np.ones((len(texts), 384), dtype="float32"))

    results = []
    for query in texts:
        tokens = [
            t for t in re.findall(r"[a-z0-9]+", query.lower())
            if t not in _STOPWORDS and len(t) > 1
        ]
        expanded_tokens: List[tuple] = [(t, 2.0) for t in tokens]
        for t in tokens:
            for syn in _SYNONYMS.get(t, []):
                expanded_tokens.append((syn, 1.0))

        if not expanded_tokens:
            mean_vec = np.mean(raw_embeddings, axis=0, keepdims=True)
            results.append(mean_vec[0])
            continue

        scores = np.zeros(len(metadatas), dtype="float32")
        for idx, meta in enumerate(metadatas):
            haystack = (
                f"{meta.get('company', '')} {meta.get('product', '')} "
                f"{meta.get('type_name', '')} {meta.get('cpu', '')} "
                f"{meta.get('ram', '')} {meta.get('memory', '')} "
                f"{meta.get('gpu', '')} {meta.get('screen_resolution', '')} "
                f"{meta.get('opsys', '')} {meta.get('weight', '')}"
            ).lower()
            score = 0.0
            for tok, weight in expanded_tokens:
                if tok in haystack:
                    score += weight
            scores[idx] = score

        top_k = min(12, len(scores))
        top_indices = np.argpartition(scores, -top_k)[-top_k:]
        top_scores = scores[top_indices]

        if np.max(top_scores) <= 0:
            mean_vec = np.mean(raw_embeddings, axis=0, keepdims=True)
            results.append(mean_vec[0])
        else:
            positive_mask = top_scores > 0
            chosen_idx = top_indices[positive_mask]
            weights = top_scores[positive_mask].reshape(-1, 1)
            centroid = np.sum(raw_embeddings[chosen_idx] * weights, axis=0)
            results.append(centroid)

    return np.asarray(results, dtype="float32")


def encode_texts(texts: Union[str, List[str]], normalize: bool = True) -> np.ndarray:
    """Encode string or list of strings into float32 (optionally normalized) 384-d embeddings."""
    is_single = isinstance(texts, str)
    text_list = [texts] if is_single else list(texts)

    if is_single and text_list[0] in _query_cache:
        return _query_cache[text_list[0]].copy()

    # Tier 1: Local SentenceTransformer
    model = get_embedding_model()
    if model is not None:
        embeddings = model.encode(text_list, normalize_embeddings=normalize, show_progress_bar=False)
        arr = np.asarray(embeddings, dtype="float32")
    else:
        # Tier 2: Hugging Face Inference API (if HF_TOKEN is set)
        hf_token = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_API_KEY") or "").strip()
        arr = _encode_via_hf_api(text_list, hf_token) if hf_token else None

        # Tier 3: Pure-NumPy semantic centroid projection
        if arr is None:
            arr = _encode_via_semantic_centroid(text_list)

        if normalize:
            arr = _l2_normalize(arr)

    if is_single:
        with _lock:
            if len(_query_cache) >= _MAX_CACHE_SIZE:
                _query_cache.clear()
            _query_cache[text_list[0]] = arr.copy()

    return arr
