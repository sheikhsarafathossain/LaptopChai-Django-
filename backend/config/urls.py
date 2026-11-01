"""
Master URL configuration for LaptopChai.
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.recommender.urls")),
    path("products/", include("apps.catalog.urls")),
    path("comparison/", include("apps.benchmark.urls")),
    path("api/v1/", include("apps.api.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.FRONTEND_DIR / "static")

