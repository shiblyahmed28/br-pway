from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("purchase-requisitions/", views.PrListView.as_view(), name="br-pr-list"),
    path("purchase-requisitions/open-lines/", views.OpenLinesView.as_view(), name="br-pr-open-lines"),
    path("purchase-requisitions/low-items/", views.LowItemsView.as_view(), name="br-pr-low-items"),
    path("purchase-requisitions/<uuid:pk>/", views.PrDetailView.as_view(), name="br-pr-detail"),
    path("purchase-requisitions/<uuid:pk>/submit/", views.PrSubmitView.as_view(), name="br-pr-submit"),
    path("purchase-requisitions/<uuid:pk>/cancel/", views.PrCancelView.as_view(), name="br-pr-cancel"),
    path("purchase-requisitions/<uuid:pk>/approve/", views.PrApproveView.as_view(), name="br-pr-approve"),
    path("purchase-requisitions/<uuid:pk>/send-back/", views.PrSendBackView.as_view(), name="br-pr-send-back"),
    path("purchase-requisitions/<uuid:pk>/reject/", views.PrRejectView.as_view(), name="br-pr-reject"),
    path("purchase-requisitions/<uuid:pk>/close/", views.PrCloseView.as_view(), name="br-pr-close"),
]
