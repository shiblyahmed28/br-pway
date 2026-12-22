from django.urls import URLPattern, URLResolver, path

from . import views, views_in, views_out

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
    path("direct-out/", views_out.DirectOutListView.as_view(), name="br-direct-out"),
    path("direct-out/stores/", views_out.DirectOutStoresView.as_view(), name="br-direct-out-stores"),
    path("direct-out/lookup/", views_out.DirectOutLookupView.as_view(), name="br-direct-out-lookup"),
    path("direct-out/stock/", views_out.DirectOutStockView.as_view(), name="br-direct-out-stock"),
    path("direct-out/<uuid:pk>/", views_out.DirectOutDetailView.as_view(), name="br-direct-out-detail"),
    path("direct-out/<uuid:pk>/submit/", views_out.DirectOutSubmitView.as_view(), name="br-direct-out-submit"),
    path("direct-out/<uuid:pk>/otp/", views_out.DirectOutOtpView.as_view(), name="br-direct-out-otp"),
    path("direct-out/<uuid:pk>/confirm/", views_out.DirectOutConfirmView.as_view(), name="br-direct-out-confirm"),
    path("direct-out/<uuid:pk>/cancel/", views_out.DirectOutCancelView.as_view(), name="br-direct-out-cancel"),
    path(
        "direct-out/<uuid:pk>/close-recovery/",
        views_in.CloseRecoveryView.as_view(),
        name="br-direct-out-close-recovery",
    ),
    path("stock-in/", views_in.StockInListView.as_view(), name="br-stock-in"),
    path("stock-in/lookup/", views_in.StockInLookupView.as_view(), name="br-stock-in-lookup"),
    path("stock-in/items/", views_in.StockInItemsView.as_view(), name="br-stock-in-items"),
    path("stock-in/<uuid:pk>/", views_in.StockInDetailView.as_view(), name="br-stock-in-detail"),
    path("stock-in/<uuid:pk>/submit/", views_in.StockInSubmitView.as_view(), name="br-stock-in-submit"),
    path("stock-in/<uuid:pk>/cancel/", views_in.StockInCancelView.as_view(), name="br-stock-in-cancel"),
]
