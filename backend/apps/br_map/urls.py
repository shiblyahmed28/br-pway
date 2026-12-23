from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("map/layers/<str:kind>.geojson", views.LayerView.as_view(), name="br-map-layer"),
    path("map/config/", views.ConfigView.as_view(), name="br-map-config"),
    path("map/<str:kind>/<str:ident>/", views.DetailView.as_view(), name="br-map-detail"),
]
