"""
Views for the AI Hybrid Recommender (Home Page).
"""

from django.shortcuts import render
from django.views import View
import numpy as np

from services.vector_store import get_vector_store
from services.embedding_service import encode_texts
from services.query_parser import parse_query_filters
from services.faiss_engine import get_faiss_engine
from services.llm_service import generate_recommendation


SAMPLE_QUERIES = [
    "best laptop for computer science students with 16GB RAM",
    "budget laptop under 500 euros for college programming",
    "lightweight ultrabook for remote work and travel",
    "gaming laptop with RTX 4070 and Intel Core i9",
    "Apple MacBook Air for video editing and battery life",
    "2 in 1 convertible laptop with touch screen for notes",
    "workstation laptop with 32GB RAM for 3D rendering"
]


class HomeView(View):
    """Handles landing page, natural language query processing, and AI recommendations."""

    def get(self, request):
        vs = get_vector_store()
        featured_laptops = vs.all_products[:6] if vs.all_products else []

        context = {
            "query": None,
            "products": featured_laptops,
            "recommendation": None,
            "sample_queries": SAMPLE_QUERIES,
            "brands": vs.brands,
            "categories": vs.categories,
            "total_products": len(vs.all_products),
            "is_home": True
        }
        return render(request, "pages/home.html", context)

    def post(self, request):
        query = request.POST.get("query", "").strip()
        vs = get_vector_store()

        if not query:
            return render(request, "pages/home.html", {
                "query": None,
                "products": vs.all_products[:6] if vs.all_products else [],
                "sample_queries": SAMPLE_QUERIES,
                "brands": vs.brands,
                "categories": vs.categories,
                "total_products": len(vs.all_products),
                "is_home": True
            })

        # 1. Encode query
        query_vector = encode_texts(query, normalize=True)

        # 2. Extract structured constraints
        filters = parse_query_filters(query, vs.brands, vs.categories)

        # 3. Metadata candidates
        candidate_indices = vs.get_metadata_candidates(filters)

        faiss_engine = get_faiss_engine(vs.raw_embeddings)

        # 4. Two-stage FAISS ranking
        if candidate_indices:
            ranked_products = faiss_engine.rank_candidates(
                query_vector=query_vector,
                candidate_indices=candidate_indices,
                all_metadatas=vs.all_metadatas,
                raw_embeddings=vs.raw_embeddings,
                top_k=20
            )
        else:
            # Fallback to pure semantic search if strict filters found 0 candidates
            all_indices = list(range(len(vs.all_metadatas)))
            ranked_products = faiss_engine.rank_candidates(
                query_vector=query_vector,
                candidate_indices=all_indices,
                all_metadatas=vs.all_metadatas,
                raw_embeddings=vs.raw_embeddings,
                top_k=20
            )

        # 5. Apply sort intent if requested
        sort_intent = filters.get("sort")
        if sort_intent == "price_desc":
            ranked_products.sort(key=lambda p: float(p.get("price_euros", 0)), reverse=True)
        elif sort_intent == "price_asc":
            ranked_products.sort(key=lambda p: float(p.get("price_euros", 0)))

        # Top 5 recommendations
        final_products = ranked_products[:5]

        # 6. RAG AI recommendation rationale
        recommendation_html = generate_recommendation(query, final_products)

        context = {
            "query": query,
            "parsed_filters": filters,
            "products": final_products,
            "recommendation": recommendation_html,
            "sample_queries": SAMPLE_QUERIES,
            "brands": vs.brands,
            "categories": vs.categories,
            "total_products": len(vs.all_products),
            "no_exact_match": len(candidate_indices) == 0,
            "is_home": True
        }
        return render(request, "pages/home.html", context)

