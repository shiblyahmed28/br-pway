from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("store-settings/", views.StoreSettingsView.as_view(), name="br-store-settings"),
    path("store-settings/defaults/", views.DefaultsView.as_view(), name="br-store-defaults"),
    path("store-settings/overrides/", views.OverrideView.as_view(), name="br-store-override"),
    path("store-settings/limits/", views.LimitsView.as_view(), name="br-store-limits"),
    path("store-settings/limits/copy/", views.LimitCopyView.as_view(), name="br-store-limits-copy"),
    path("store-settings/limits/<uuid:limit_id>/", views.LimitDetailView.as_view(), name="br-store-limit"),
    path("store-settings/chains/", views.ChainView.as_view(), name="br-store-chains"),
    path("store-settings/approver/", views.SubdivisionView.as_view(), name="br-store-approver"),
    path("store-settings/work-types/", views.WorkTypesView.as_view(), name="br-store-work-types"),
    path(
        "store-settings/work-types/<uuid:work_type_id>/", views.WorkTypeDetailView.as_view(), name="br-store-work-type"
    ),
]
