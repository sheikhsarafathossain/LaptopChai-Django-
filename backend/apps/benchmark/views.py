"""
Views for the FAISS Multi-Index Benchmarking Suite.
Evaluates KNN, IVF, PQ, IVF+PQ, and HNSW indices on latency, recall, precision, and retrieval accuracy.
"""

from django.shortcuts import render
from django.views import View

from services.vector_store import get_vector_store
from services.embedding_service import encode_texts
from services.faiss_engine import get_faiss_engine


BENCHMARK_PRESET_QUERIES = [
    "best laptop for computer science students with 16GB RAM",
    "budget laptop under 400 euros for high school",
    "lightweight ultrabook for traveling and remote work",
    "gaming laptop with RTX 4070 and Intel Core i9",
    "Apple MacBook Air M5 for video editing",
    "high performance workstation laptop for 3D rendering",
    "best laptop for music production and FL Studio",
    "touch screen laptop for digital art and drawing",
]

ALGO_DESCRIPTIONS = {
    "KNN (Ground Truth)": {
        "short": "Exhaustive Flat L2",
        "complexity": "O(N x d)",
        "summary": "Computes exact Euclidean distance against every vector in the catalog for 100% baseline recall.",
    },
    "IVF": {
        "short": "Inverted File (nlist=32)",
        "complexity": "O(nprobe x N/nlist)",
        "summary": "Partitions the embedding space into 32 Voronoi clusters and probes the 8 nearest buckets.",
    },
    "PQ": {
        "short": "Product Quantization (m=16)",
        "complexity": "Compressed codes",
        "summary": "Compresses 384-d vectors into 16 quantized subvectors for minimal memory footprint.",
    },
    "IVF+PQ": {
        "short": "Hybrid Inverted PQ",
        "complexity": "Clustered + Compressed",
        "summary": "Combines Voronoi cluster pruning with Product Quantization for high-scale datasets.",
    },
    "HNSW": {
        "short": "Small World Graph (M=32)",
        "complexity": "O(log N)",
        "summary": "Navigates a hierarchical proximity graph for sub-millisecond search and high recall.",
    },
}


class BenchmarkView(View):
    """FAISS index evaluation view."""

    def get(self, request):
        return render(request, "pages/comparison.html", {
            "query": None,
            "stats": None,
            "preset_queries": BENCHMARK_PRESET_QUERIES,
            "algo_cards": ALGO_DESCRIPTIONS,
            "is_comparison": True,
        })

    def post(self, request):
        query = request.POST.get("query", "").strip()
        if not query:
            return self.get(request)

        vs = get_vector_store()
        query_vector = encode_texts(query, normalize=True)
        faiss_engine = get_faiss_engine(vs.raw_embeddings)

        stats = faiss_engine.benchmark_query(
            query_vector=query_vector,
            all_metadatas=vs.all_metadatas,
            k=5,
            iterations=10,
        )

        knn_latency = next((s["latency_ms"] for s in stats if s["name"] == "KNN (Ground Truth)"), 0.0)
        max_latency = max((s["latency_ms"] for s in stats), default=1.0) or 1.0

        for s in stats:
            meta_info = ALGO_DESCRIPTIONS.get(s["name"], {})
            s["short_type"] = meta_info.get("short", s["name"])
            s["complexity"] = meta_info.get("complexity", "")
            s["recall_pct"] = int(round(s["recall_5"] * 100))
            s["precision_pct"] = int(round(s["precision_5"] * 100))
            s["latency_bar_pct"] = max(8, min(100, int(round((s["latency_ms"] / max_latency) * 100))))
            s["speedup"] = round(knn_latency / s["latency_ms"], 2) if s["latency_ms"] > 0 and knn_latency > 0 else 1.0
            for p in s.get("products", []):
                if "similarity_score" in p and p["similarity_score"] is not None:
                    p["match_percent"] = max(1, min(99, int(round(float(p["similarity_score"]) * 100))))

        fastest = min(stats, key=lambda s: s["latency_ms"]) if stats else None
        highest_recall = max(stats, key=lambda s: s["recall_5"]) if stats else None

        context = {
            "query": query,
            "stats": stats,
            "fastest": fastest,
            "highest_recall": highest_recall,
            "preset_queries": BENCHMARK_PRESET_QUERIES,
            "algo_cards": ALGO_DESCRIPTIONS,
            "is_comparison": True,
        }
        return render(request, "pages/comparison.html", context)
