"""
REST API Endpoints for Headless Clients and Integrations.
"""

import json
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from services.vector_store import get_vector_store
from services.embedding_service import encode_texts
from services.query_parser import parse_query_filters
from services.faiss_engine import get_faiss_engine
from services.llm_service import generate_recommendation


class HealthCheckView(View):
    """System health check and vector store status."""

    def get(self, request):
        vs = get_vector_store()
        faiss_engine = get_faiss_engine(vs.raw_embeddings)
        return JsonResponse({
            "status": "healthy",
            "service": "LaptopChai Enterprise Recommender",
            "version": "1.0.0",
            "vector_store": {
                "total_products": len(vs.all_products),
                "total_vectors": len(vs.all_metadatas),
                "embedding_dimension": vs.raw_embeddings.shape[1] if vs.raw_embeddings is not None else 0,
                "available_brands": len(vs.brands),
                "available_categories": len(vs.categories)
            },
            "faiss_indices": list(faiss_engine.indices.keys())
        })


@method_decorator(csrf_exempt, name="dispatch")
class RecommendApiView(View):
    """JSON API for hybrid vector recommendations and AI explanation."""

    def post(self, request):
        try:
            body = json.loads(request.body.decode("utf-8")) if request.body else {}
        except Exception:
            body = {}

        query = body.get("query", request.POST.get("query", "")).strip()
        if not query:
            return JsonResponse({"error": "Missing 'query' parameter"}, status=400)

        vs = get_vector_store()
        query_vector = encode_texts(query, normalize=True)
        filters = parse_query_filters(query, vs.brands, vs.categories)
        candidate_indices = vs.get_metadata_candidates(filters)

        faiss_engine = get_faiss_engine(vs.raw_embeddings)
        search_candidates = candidate_indices if candidate_indices else list(range(len(vs.all_metadatas)))
        ranked_products = faiss_engine.rank_candidates(
            query_vector=query_vector,
            candidate_indices=search_candidates,
            all_metadatas=vs.all_metadatas,
            raw_embeddings=vs.raw_embeddings,
            top_k=20
        )

        sort_intent = filters.get("sort")
        if sort_intent == "price_desc":
            ranked_products.sort(key=lambda p: float(p.get("price_euros", 0)), reverse=True)
        elif sort_intent == "price_asc":
            ranked_products.sort(key=lambda p: float(p.get("price_euros", 0)))

        top_products = ranked_products[:5]
        recommendation_html = generate_recommendation(query, top_products)

        return JsonResponse({
            "query": query,
            "parsed_filters": filters,
            "matched_candidates": len(candidate_indices),
            "recommendation_html": recommendation_html,
            "products": top_products
        })


class ProductsApiView(View):
    """JSON API for catalog listing with filtering."""

    def get(self, request):
        vs = get_vector_store()
        products = vs.all_products

        brand = request.GET.get("brand", "").strip().lower()
        if brand:
            products = [p for p in products if p.get("company", "").lower() == brand]

        category = request.GET.get("category", "").strip().lower()
        if category:
            products = [p for p in products if category in p.get("type_name", "").lower()]

        min_price = request.GET.get("min_price")
        if min_price:
            try:
                products = [p for p in products if float(p.get("price_euros", 0)) >= float(min_price)]
            except ValueError:
                pass

        max_price = request.GET.get("max_price")
        if max_price:
            try:
                products = [p for p in products if float(p.get("price_euros", 0)) <= float(max_price)]
            except ValueError:
                pass

        limit = min(int(request.GET.get("limit", 20)), 100)
        offset = int(request.GET.get("offset", 0))

        return JsonResponse({
            "total": len(products),
            "offset": offset,
            "limit": limit,
            "products": products[offset:offset + limit]
        })


@method_decorator(csrf_exempt, name="dispatch")
class BenchmarkApiView(View):
    """JSON API to evaluate FAISS algorithms."""

    def post(self, request):
        try:
            body = json.loads(request.body.decode("utf-8")) if request.body else {}
        except Exception:
            body = {}

        query = body.get("query", request.POST.get("query", "")).strip()
        k = int(body.get("k", 5))

        if not query:
            return JsonResponse({"error": "Missing 'query' parameter"}, status=400)

        vs = get_vector_store()
        query_vector = encode_texts(query, normalize=True)
        faiss_engine = get_faiss_engine(vs.raw_embeddings)

        stats = faiss_engine.benchmark_query(
            query_vector=query_vector,
            all_metadatas=vs.all_metadatas,
            k=k,
            iterations=10
        )

        return JsonResponse({
            "query": query,
            "k": k,
            "benchmarks": stats
        })

