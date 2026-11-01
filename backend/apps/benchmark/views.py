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
    "touch screen laptop for digital art and drawing"
]


class BenchmarkView(View):
    """FAISS index evaluation view."""

    def get(self, request):
        return render(request, "pages/comparison.html", {
            "query": None,
            "stats": None,
            "preset_queries": BENCHMARK_PRESET_QUERIES,
            "is_comparison": True
        })

    def post(self, request):
        query = request.POST.get("query", "").strip()
        if not query:
            return render(request, "pages/comparison.html", {
                "query": None,
                "stats": None,
                "preset_queries": BENCHMARK_PRESET_QUERIES,
                "is_comparison": True
            })

        vs = get_vector_store()
        query_vector = encode_texts(query, normalize=True)
        faiss_engine = get_faiss_engine(vs.raw_embeddings)

        stats = faiss_engine.benchmark_query(
            query_vector=query_vector,
            all_metadatas=vs.all_metadatas,
            k=5,
            iterations=10
        )

        # Calculate best performers
        fastest = min(stats, key=lambda s: s["latency_ms"]) if stats else None
        highest_recall = max(stats, key=lambda s: s["recall_5"]) if stats else None

        context = {
            "query": query,
            "stats": stats,
            "fastest": fastest,
            "highest_recall": highest_recall,
            "preset_queries": BENCHMARK_PRESET_QUERIES,
            "is_comparison": True
        }
        return render(request, "pages/comparison.html", context)

