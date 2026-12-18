from django.urls import path

from . import views

urlpatterns = [
    path("item-valuations/", views.ItemValuationViewSet.as_view({"get": "list"}), name="item-valuation-list"),
    path(
        "item-valuations/<uuid:pk>/",
        views.ItemValuationViewSet.as_view({"get": "retrieve"}),
        name="item-valuation-detail",
    ),
]
