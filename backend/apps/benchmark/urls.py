"""
URLs for the Benchmark application.
"""

from django.urls import path
from .views import BenchmarkView

urlpatterns = [
    path("", BenchmarkView.as_view(), name="comparison"),
]

