from django.urls import path

from . import views, views_units

UnitViews = views_units.UnitViewSet

urlpatterns = [
    path("item-valuations/", views.ItemValuationViewSet.as_view({"get": "list"}), name="item-valuation-list"),
    path(
        "item-valuations/<uuid:pk>/",
        views.ItemValuationViewSet.as_view({"get": "retrieve"}),
        name="item-valuation-detail",
    ),
    path("lots/", views_units.LotViewSet.as_view({"get": "list", "post": "create"}), name="lot-list"),
    path(
        "lots/<uuid:pk>/",
        views_units.LotViewSet.as_view({"get": "retrieve", "patch": "partial_update"}),
        name="lot-detail",
    ),
    path("units/", views_units.UnitViewSet.as_view({"get": "list"}), name="unit-list"),
    path("units/<uuid:pk>/", views_units.UnitViewSet.as_view({"get": "retrieve"}), name="unit-detail"),
    path("units/<uuid:pk>/children/", UnitViews.as_view({"get": "children"}), name="unit-children"),
    path("units/<uuid:pk>/history/", UnitViews.as_view({"get": "history"}), name="unit-history"),
    path("units/<uuid:pk>/attach/", UnitViews.as_view({"post": "attach"}), name="unit-attach"),
    path("units/<uuid:pk>/detach/", UnitViews.as_view({"post": "detach"}), name="unit-detach"),
    path(
        "identifiers/",
        views_units.IdentifierViewSet.as_view({"get": "list", "post": "create"}),
        name="identifier-list",
    ),
    path(
        "identifiers/<uuid:pk>/", views_units.IdentifierViewSet.as_view({"get": "retrieve"}), name="identifier-detail"
    ),
    path(
        "identifiers/<uuid:pk>/deactivate/",
        views_units.IdentifierViewSet.as_view({"post": "deactivate"}),
        name="identifier-deactivate",
    ),
]
