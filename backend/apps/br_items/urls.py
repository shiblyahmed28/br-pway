from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("items/<uuid:item_id>/profile/", views.ItemProfileView.as_view(), name="br-item-profile"),
    path(
        "items/<uuid:item_id>/office-settings/", views.ItemOfficeSettingsView.as_view(), name="br-item-office-settings"
    ),
    path("items/<uuid:item_id>/reorder-levels/", views.ItemReorderView.as_view(), name="br-item-reorder-levels"),
]
