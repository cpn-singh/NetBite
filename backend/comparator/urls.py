from django.urls import path
from . import views

urlpatterns = [
    path("compare/", views.compare_dishes, name="compare-dishes"),
    path("compare-cart/", views.compare_cart, name="compare-cart"),
    path("ingest/promo/", views.ingest_promo, name="ingest-promo"),
]
