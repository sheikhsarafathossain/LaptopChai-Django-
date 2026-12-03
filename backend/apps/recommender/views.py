"""
Views for the LaptopChai Home Page and Smart Search.
"""

from collections import Counter
from django.shortcuts import render
from django.views import View

from services.vector_store import get_vector_store
from services.embedding_service import encode_texts
from services.query_parser import parse_query_filters
from services.faiss_engine import get_faiss_engine
from services.llm_service import generate_recommendation


SAMPLE_QUERIES = [
    ("CS Student · 16GB RAM", "best laptop for computer science students with 16GB RAM"),
    ("Budget Under €500", "budget laptop under 500 euros for everyday use"),
    ("Travel Ultrabook", "lightweight ultrabook for remote work and travel"),
    ("Gaming · RTX 4070", "gaming laptop with RTX 4070 and Intel Core i9"),
    ("MacBook Air", "Apple MacBook Air for video editing"),
    ("2-in-1 Touchscreen", "2 in 1 convertible laptop with touch screen"),
]


def _pick_featured_products(products, limit=6):
    """Select diverse featured laptops across distinct brands."""
    if not products:
        return []
    featured = []
    seen_brands = set()
    for p in reversed(products):
        brand = p.get("company", "")
        if brand not in seen_brands and float(p.get("price_euros", 0)) >= 450:
            featured.append(p)
            seen_brands.add(brand)
        if len(featured) >= limit:
            break
    if len(featured) < limit:
        seen_ids = {p.get("laptop_ID") for p in featured}
        for p in products:
            if p.get("laptop_ID") not in seen_ids:
                featured.append(p)
                seen_ids.add(p.get("laptop_ID"))
            if len(featured) >= limit:
                break
    return featured


def _build_category_cards(products):
    """Return clean storefront category links with inventory counts."""
    counts = Counter(p.get("type_name", "Notebook") for p in products)
    catalog_meta = [
        ("Ultrabook", "fa-feather-pointed"),
        ("Gaming", "fa-gamepad"),
        ("Notebook", "fa-laptop"),
        ("2 in 1 Convertible", "fa-tablet-screen-button"),
        ("Workstation", "fa-desktop"),
    ]
    return [
        {"name": name, "icon": icon, "count": counts.get(name, 0)}
        for name, icon in catalog_meta
    ]


class HomeView(View):
    """Storefront homepage with natural language laptop search."""

    def get(self, request):
        vs = get_vector_store()
        context = {
            "query": None,
            "products": _pick_featured_products(vs.all_products, limit=8),
            "category_cards": _build_category_cards(vs.all_products),
            "recommendation": None,
            "sample_queries": SAMPLE_QUERIES,
            "brands": vs.brands,
            "top_brands": ["Apple", "Lenovo", "Dell", "HP", "Asus", "MSI", "Acer", "Microsoft", "Gigabyte", "Razer"],
            "is_home": True,
        }
        return render(request, "pages/home.html", context)

    def post(self, request):
        query = request.POST.get("query", "").strip()
        vs = get_vector_store()

        if not query:
            return self.get(request)

        query_vector = encode_texts(query, normalize=True)
        filters = parse_query_filters(query, vs.brands, vs.categories)
        candidate_indices = vs.get_metadata_candidates(filters)
        faiss_engine = get_faiss_engine(vs.raw_embeddings)

        if candidate_indices:
            ranked_products = faiss_engine.rank_candidates(
                query_vector=query_vector,
                candidate_indices=candidate_indices,
                all_metadatas=vs.all_metadatas,
                raw_embeddings=vs.raw_embeddings,
                top_k=20,
            )
        else:
            all_indices = list(range(len(vs.all_metadatas)))
            ranked_products = faiss_engine.rank_candidates(
                query_vector=query_vector,
                candidate_indices=all_indices,
                all_metadatas=vs.all_metadatas,
                raw_embeddings=vs.raw_embeddings,
                top_k=20,
            )

        sort_intent = filters.get("sort")
        if sort_intent == "price_desc":
            ranked_products.sort(key=lambda p: float(p.get("price_euros", 0)), reverse=True)
        elif sort_intent == "price_asc":
            ranked_products.sort(key=lambda p: float(p.get("price_euros", 0)))

        final_products = ranked_products[:8]
        recommendation_html = generate_recommendation(query, final_products)

        context = {
            "query": query,
            "parsed_filters": filters,
            "products": final_products,
            "recommendation": recommendation_html,
            "sample_queries": SAMPLE_QUERIES,
            "brands": vs.brands,
            "no_exact_match": len(candidate_indices) == 0,
            "is_home": True,
        }
        return render(request, "pages/home.html", context)
