from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def root_health(request):
    return JsonResponse(
        {
            "status": "ok",
            "service": "NetBite API",
            "endpoints": [
                "/api/compare/",
                "/api/compare-cart/",
                "/api/ingest/promo/",
            ],
        }
    )


urlpatterns = [
    path("", root_health, name="root-health"),
    path("admin/", admin.site.urls),
    path("api/", include("comparator.urls")),
]
