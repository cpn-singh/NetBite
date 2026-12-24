from django.urls import path
from . import views

urlpatterns = [
    path("locations/", views.list_locations, name="list-locations"),
    path("compare/", views.compare_dishes, name="compare-dishes"),
    path("compare-cart/", views.compare_cart, name="compare-cart"),
    path("ingest/promo/", views.ingest_promo, name="ingest-promo"),
    path("ai/sync-price/", views.ai_sync_price, name="ai-sync-price"),
    path("cron/sync-offers/", views.cron_sync_offers, name="cron-sync-offers"),
]
