from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("items/", views.ItemMasterView.as_view(), name="br-item-master"),
    path("items/similar/", views.ItemSimilarView.as_view(), name="br-item-similar"),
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
]
