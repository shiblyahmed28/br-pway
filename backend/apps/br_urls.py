"""BR edition URLs, mounted at /api/v1/br/ by one line in config/urls.py. Each BR app has its own urls.py."""

from django.urls import URLPattern, URLResolver, include, path

urlpatterns: list[URLPattern | URLResolver] = [
    path("", include("apps.br_org.urls")),
    path("", include("apps.br_comms.urls")),
    path("", include("apps.br_items.urls")),
    path("", include("apps.br_store.urls")),
    path("", include("apps.br_transfer.urls")),
    path("", include("apps.br_purchase.urls")),
    path("", include("apps.br_reports.urls")),
    path("", include("apps.br_dash.urls")),
    path("", include("apps.br_map.urls")),
]
