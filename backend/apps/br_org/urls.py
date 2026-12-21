from django.urls import URLPattern, URLResolver, path

from . import views

# Office keys can hold a `/` (`SSAE/WAY-CML`), so they are matched with the path converter. Longer patterns first.
urlpatterns: list[URLPattern | URLResolver] = [
    path("config/", views.BrConfigView.as_view(), name="br-config"),
    path("me/scope/", views.MyScopeView.as_view(), name="br-me-scope"),
    path("offices/tree/", views.OfficeTreeView.as_view(), name="br-office-tree"),
    path("offices/", views.OfficeListView.as_view(), name="br-office-list"),
    path("offices/<path:key>/roles/<str:role_code>/", views.OfficeRoleDetailView.as_view(), name="br-office-role"),
    path("offices/<path:key>/roles/", views.OfficeRolesView.as_view(), name="br-office-roles"),
    path("offices/<path:key>/", views.OfficeDetailView.as_view(), name="br-office-detail"),
]
