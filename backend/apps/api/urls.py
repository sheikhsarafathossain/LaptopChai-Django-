"""
URLs for the REST API.
"""

from django.urls import path
from .views import HealthCheckView, RecommendApiView, ProductsApiView, BenchmarkApiView

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="api_health"),
    path("recommend/", RecommendApiView.as_view(), name="api_recommend"),
    path("products/", ProductsApiView.as_view(), name="api_products"),
    path("faiss/compare/", BenchmarkApiView.as_view(), name="api_faiss_compare"),
]

