"""
Views for the Laptop Catalog and Faceted Filtering.
"""

from django.shortcuts import render
from django.views import View
from django.core.paginator import Paginator
import re

from services.vector_store import get_vector_store
from services.query_parser import extract_ram_gb


class CatalogView(View):
    """Product catalog with faceted sidebar filters, search bar, sorting, and pagination."""

    ITEMS_PER_PAGE = 12

    def get(self, request):
        vs = get_vector_store()
        all_laptops = vs.all_products

        # Filter parameters
        brand = request.GET.get("brand", "").strip()
        category = request.GET.get("category", "").strip()
        min_price = request.GET.get("min_price", "").strip()
        max_price = request.GET.get("max_price", "").strip()
        min_ram = request.GET.get("ram", "").strip()
        search_kw = request.GET.get("q", "").strip().lower()
        sort_by = request.GET.get("sort", "none")

        filtered = list(all_laptops)

        # 1. Search keyword
        if search_kw:
            filtered = [
                p for p in filtered
                if search_kw in f"{p.get('company', '')} {p.get('product', '')} {p.get('cpu', '')} {p.get('gpu', '')}".lower()
            ]

        # 2. Brand
        if brand:
            filtered = [p for p in filtered if p.get("company", "").lower() == brand.lower()]

        # 3. Category / TypeName
        if category:
            filtered = [p for p in filtered if category.lower() in p.get("type_name", "").lower()]

        # 4. Price range
        if min_price:
            try:
                min_p = float(min_price)
                filtered = [p for p in filtered if float(p.get("price_euros", 0)) >= min_p]
            except ValueError:
                pass

        if max_price:
            try:
                max_p = float(max_price)
                filtered = [p for p in filtered if float(p.get("price_euros", 0)) <= max_p]
            except ValueError:
                pass

        # 5. Min RAM
        if min_ram:
            try:
                target_ram = float(re.sub(r"[^\d.]", "", min_ram))
                filtered = [
                    p for p in filtered
                    if (extract_ram_gb(p) or 0) >= target_ram
                ]
            except ValueError:
                pass

        # 6. Sorting
        if sort_by == "price_asc":
            filtered.sort(key=lambda p: float(p.get("price_euros", 0)))
        elif sort_by == "price_desc":
            filtered.sort(key=lambda p: float(p.get("price_euros", 0)), reverse=True)
        elif sort_by == "name_asc":
            filtered.sort(key=lambda p: f"{p.get('company', '')} {p.get('product', '')}".lower())
        elif sort_by == "screen_desc":
            filtered.sort(key=lambda p: float(p.get("inches", 0)), reverse=True)

        # Pagination
        paginator = Paginator(filtered, self.ITEMS_PER_PAGE)
        page_number = request.GET.get("page", 1)
        page_obj = paginator.get_page(page_number)
        page_range = paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1)

        # Preserve query params for pagination links
        query_dict = request.GET.copy()
        if "page" in query_dict:
            query_dict.pop("page")
        preserved_params = query_dict.urlencode()

        context = {
            "products": page_obj.object_list,
            "page_obj": page_obj,
            "page_range": page_range,
            "paginator": paginator,
            "total_count": len(filtered),
            "brands": vs.brands,
            "categories": vs.categories,
            "selected_brand": brand,
            "selected_category": category,
            "min_price": min_price,
            "max_price": max_price,
            "selected_ram": min_ram,
            "search_query": search_kw,
            "sort_by": sort_by,
            "preserved_params": preserved_params,
            "is_catalog": True
        }
        return render(request, "pages/products.html", context)

