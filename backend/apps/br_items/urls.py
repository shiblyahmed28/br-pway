from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("items/", views.ItemMasterView.as_view(), name="br-item-master"),
    path("items/import/template/", views.ItemImportTemplateView.as_view(), name="br-item-import-template"),
    path("items/import/", views.ItemImportView.as_view(), name="br-item-import"),
    path("items/similar/", views.ItemSimilarView.as_view(), name="br-item-similar"),
    path("items/<uuid:item_id>/classification/", views.ItemClassificationView.as_view(), name="br-item-class"),
    path("items/<uuid:item_id>/profile/", views.ItemProfileView.as_view(), name="br-item-profile"),
    path(
        "items/<uuid:item_id>/office-settings/", views.ItemOfficeSettingsView.as_view(), name="br-item-office-settings"
    ),
    path("items/<uuid:item_id>/reorder-levels/", views.ItemReorderView.as_view(), name="br-item-reorder-levels"),
    path("item-cleanup/", views.CleanupListView.as_view(), name="br-item-cleanup"),
    path("item-cleanup/<uuid:batch_id>/", views.CleanupDetailView.as_view(), name="br-item-cleanup-detail"),
    path(
        "item-cleanup/<uuid:batch_id>/groups/<uuid:group_id>/",
        views.CleanupGroupView.as_view(),
        name="br-item-cleanup-group",
    ),
    path("item-cleanup/<uuid:batch_id>/approve/", views.CleanupApproveView.as_view(), name="br-item-cleanup-approve"),
    path("item-cleanup/<uuid:batch_id>/export/", views.CleanupExportView.as_view(), name="br-item-cleanup-export"),
    path("opening/", views.OpeningListView.as_view(), name="br-opening-list"),
    path("opening/<path:office_key>/grid/", views.OpeningGridView.as_view(), name="br-opening-grid"),
    path("opening/<path:office_key>/lines/", views.OpeningLinesView.as_view(), name="br-opening-lines"),
    path("opening/<path:office_key>/submit/", views.OpeningSubmitView.as_view(), name="br-opening-submit"),
    path("opening/<path:office_key>/approve/", views.OpeningApproveView.as_view(), name="br-opening-approve"),
    path("opening/<path:office_key>/send-back/", views.OpeningSendBackView.as_view(), name="br-opening-send-back"),
    path("opening/<path:office_key>/template/", views.OpeningTemplateView.as_view(), name="br-opening-template"),
    path("opening/<path:office_key>/import/", views.OpeningImportView.as_view(), name="br-opening-import"),
    path("opening/<path:office_key>/", views.OpeningDetailView.as_view(), name="br-opening-detail"),
]
