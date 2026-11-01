"""
FAISS Multi-Index Engine & Benchmarking Suite.
Maintains and benchmarks the 5 ANN algorithms:
1. KNN (Ground Truth, IndexFlatL2)
2. IVF (IndexIVFFlat)
3. PQ (IndexPQ)
4. IVF+PQ (IndexIVFPQ)
5. HNSW (IndexHNSWFlat)
"""

import time
import threading
import numpy as np
import faiss
from typing import Dict, Any, List, Optional, Tuple


class FaissEngine:
    """Manages FAISS approximate nearest neighbor index structures and benchmarking."""

    def __init__(self, raw_embeddings: Optional[np.ndarray] = None):
        self.indices: Dict[str, Any] = {}
        self.dimension = 0
        if raw_embeddings is not None and len(raw_embeddings) > 0:
            self.build_indices(raw_embeddings)

    def build_indices(self, raw_embeddings: np.ndarray):
        """Construct the 5 FAISS indices from normalized dense embeddings."""
        embeddings = np.ascontiguousarray(raw_embeddings, dtype="float32")
        faiss.normalize_L2(embeddings)
        self.dimension = embeddings.shape[1]
        n_vectors = embeddings.shape[0]

        print(f"[FaissEngine] Building 5 FAISS indices for {n_vectors} vectors (dim={self.dimension})...")

        # 1. KNN (Ground Truth)
        index_flat = faiss.IndexFlatL2(self.dimension)
        index_flat.add(embeddings)

        # 2. IVF
        nlist = min(32, max(4, int(np.sqrt(n_vectors))))
        quantizer_ivf = faiss.IndexFlatL2(self.dimension)
        index_ivf = faiss.IndexIVFFlat(quantizer_ivf, self.dimension, nlist, faiss.METRIC_L2)
        index_ivf.train(embeddings)
        index_ivf.add(embeddings)
        index_ivf.nprobe = min(8, nlist)

        # 3. PQ
        m_pq = 16
        # nbits requires 2^nbits <= n_vectors
        max_nbits = int(np.floor(np.log2(max(4, n_vectors))))
        nbits = min(8, max(2, max_nbits))
        index_pq = faiss.IndexPQ(self.dimension, m_pq, nbits)
        index_pq.train(embeddings)
        index_pq.add(embeddings)

        # 4. IVF+PQ
        quantizer_ivfpq = faiss.IndexFlatL2(self.dimension)
        index_ivfpq = faiss.IndexIVFPQ(quantizer_ivfpq, self.dimension, nlist, m_pq, nbits)
        index_ivfpq.train(embeddings)
        index_ivfpq.add(embeddings)
        index_ivfpq.nprobe = min(8, nlist)

        # 5. HNSW
        M = 32
        index_hnsw = faiss.IndexHNSWFlat(self.dimension, M, faiss.METRIC_L2)
        index_hnsw.hnsw.efConstruction = 200
        index_hnsw.hnsw.efSearch = 128
        index_hnsw.add(embeddings)

        self.indices = {
            "KNN (Ground Truth)": index_flat,
            "IVF": index_ivf,
            "PQ": index_pq,
            "IVF+PQ": index_ivfpq,
            "HNSW": index_hnsw
        }
        print("[FaissEngine] All 5 FAISS indices built and ready.")

    def rank_candidates(
        self,
        query_vector: np.ndarray,
        candidate_indices: List[int],
        all_metadatas: List[Dict[str, Any]],
        raw_embeddings: np.ndarray,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Rank metadata-filtered candidate vectors using an exact Flat L2 index.
        Deduplicates chunks belonging to the same laptop.
        """
        if not candidate_indices:
            return []

        cand_embeddings = np.ascontiguousarray(raw_embeddings[candidate_indices], dtype="float32")
        cand_index = faiss.IndexFlatL2(cand_embeddings.shape[1])
        cand_index.add(cand_embeddings)

        k = min(top_k * 5, len(candidate_indices))
        query_vec = np.ascontiguousarray(query_vector, dtype="float32")
        distances, local_indices = cand_index.search(query_vec, k)

        results = []
        seen_laptop_ids = set()

        for j in range(len(local_indices[0])):
            local_idx = local_indices[0][j]
            if local_idx == -1:
                continue

            orig_idx = candidate_indices[local_idx]
            meta = all_metadatas[orig_idx]
            laptop_id = meta.get("laptop_ID")

            if laptop_id in seen_laptop_ids:
                continue

            dist = float(distances[0][j])
            similarity_score = round(max(0.0, 1.0 - (dist / 2.0)), 4)
            prod = meta.copy()
            prod["similarity_score"] = similarity_score
            results.append(prod)
            seen_laptop_ids.add(laptop_id)

            if len(results) >= top_k:
                break

        return results

    def benchmark_query(
        self,
        query_vector: np.ndarray,
        all_metadatas: List[Dict[str, Any]],
        k: int = 5,
        iterations: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Run multi-algorithm benchmark on a single query vector.
        Calculates precision@k, recall@k relative to KNN ground truth, latency in ms,
        and top retrieved products.
        """
        if not self.indices:
            return []

        query_vec = np.ascontiguousarray(query_vector, dtype="float32")

        # 1. Ground truth search
        gt_index = self.indices["KNN (Ground Truth)"]
        _, gt_indices = gt_index.search(query_vec, k)
        gt_set = set(gt_indices[0])

        stats = []

        for name, index in self.indices.items():
            # Warmup
            _ = index.search(query_vec, k)

            # Measure latency
            start_time = time.perf_counter()
            for _ in range(iterations):
                D, I = index.search(query_vec, k)
            end_time = time.perf_counter()

            avg_latency_ms = ((end_time - start_time) / iterations) * 1000.0

            returned_set = set(I[0])
            intersection = len(returned_set.intersection(gt_set))
            recall = intersection / k if k > 0 else 0.0
            precision = intersection / k if k > 0 else 0.0

            # Map top products
            top_products = []
            seen_ids = set()

            for j in range(k):
                idx = I[0][j]
                if idx == -1 or idx >= len(all_metadatas):
                    continue

                meta = all_metadatas[idx].copy()
                laptop_id = meta.get("laptop_ID")
                if laptop_id in seen_ids:
                    continue

                dist = float(D[0][j])
                similarity_score = round(max(0.0, 1.0 - (dist / 2.0)), 4)
                meta["similarity_score"] = similarity_score
                top_products.append(meta)
                seen_ids.add(laptop_id)

            stats.append({
                "name": name,
                "recall_5": round(recall, 4),
                "precision_5": round(precision, 4),
                "latency_ms": round(avg_latency_ms, 3),
                "products": top_products
            })

        return stats

    def measure_training_times(self, raw_embeddings: np.ndarray) -> Dict[str, float]:
        """Measure training times for IVF, PQ, and IVF+PQ indices."""
        embeddings = np.ascontiguousarray(raw_embeddings, dtype="float32")
        dim = embeddings.shape[1]
        n_vectors = embeddings.shape[0]
        nlist = min(32, max(4, int(np.sqrt(n_vectors))))
        m_pq = 16
        max_nbits = int(np.floor(np.log2(max(4, n_vectors))))
        nbits = min(8, max(2, max_nbits))

        times = {
            "KNN (Ground Truth)": 0.0,
            "HNSW": 0.0
        }

        # IVF training
        start = time.perf_counter()
        ivf = faiss.IndexIVFFlat(faiss.IndexFlatL2(dim), dim, nlist, faiss.METRIC_L2)
        ivf.train(embeddings)
        times["IVF"] = round(time.perf_counter() - start, 4)

        # PQ training
        start = time.perf_counter()
        pq = faiss.IndexPQ(dim, m_pq, nbits)
        pq.train(embeddings)
        times["PQ"] = round(time.perf_counter() - start, 4)

        # IVF+PQ training
        start = time.perf_counter()
        ivfpq = faiss.IndexIVFPQ(faiss.IndexFlatL2(dim), dim, nlist, m_pq, nbits)
        ivfpq.train(embeddings)
        times["IVF+PQ"] = round(time.perf_counter() - start, 4)

        return times


_engine_instance = None
_engine_lock = threading.RLock()


def get_faiss_engine(raw_embeddings: Optional[np.ndarray] = None) -> FaissEngine:
    """Thread-safe singleton getter for FaissEngine."""
    global _engine_instance
    if _engine_instance is None:
        with _engine_lock:
            if _engine_instance is None:
                if raw_embeddings is None:
                    from .vector_store import get_vector_store
                    vs = get_vector_store()
                    raw_embeddings = vs.raw_embeddings
                _engine_instance = FaissEngine(raw_embeddings)
    return _engine_instance
