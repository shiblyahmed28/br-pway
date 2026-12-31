from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("transfer-requests/", views.RequestListView.as_view(), name="br-transfer-requests"),
    path("transfer-requests/<uuid:pk>/", views.RequestDetailView.as_view(), name="br-transfer-request"),
    path("transfer-requests/<uuid:pk>/reject/", views.RequestRejectView.as_view(), name="br-transfer-request-reject"),
    path("transfer-requests/<uuid:pk>/pass-on/", views.RequestPassOnView.as_view(), name="br-transfer-request-pass-on"),
    path("transfer-stores/", views.AskStoresView.as_view(), name="br-transfer-stores"),
    path("transfer-items/", views.ItemsView.as_view(), name="br-transfer-items"),
    path("transfer-people/", views.PeopleView.as_view(), name="br-transfer-people"),
    path("availability/", views.AvailabilityView.as_view(), name="br-transfer-availability"),
    path("transfer-orders/", views.OrderListView.as_view(), name="br-transfer-orders"),
    path("transfer-orders/<uuid:pk>/", views.OrderDetailView.as_view(), name="br-transfer-order"),
    path("transfer-orders/<uuid:pk>/otp/", views.OrderReadyView.as_view(), name="br-transfer-otp"),
    path("transfer-orders/<uuid:pk>/dispatch/", views.OrderDispatchView.as_view(), name="br-transfer-dispatch"),
    path("transfer-orders/<uuid:pk>/deny/", views.OrderDenyView.as_view(), name="br-transfer-deny"),
    path("transfer-orders/<uuid:pk>/close-paper/", views.OrderClosePaperView.as_view(), name="br-transfer-close-paper"),
    path("transfer-orders/<uuid:pk>/recount/", views.OrderRecountView.as_view(), name="br-transfer-recount"),
    path("transfer-orders/<uuid:pk>/receive/", views.OrderReceiveView.as_view(), name="br-transfer-receive"),
    path("transfer-orders/<uuid:pk>/cancel/", views.OrderCancelView.as_view(), name="br-transfer-cancel"),
    path("transfer-orders/<uuid:pk>/inspection/team/", views.InspectionTeamView.as_view(), name="br-transfer-team"),
    path(
        "transfer-orders/<uuid:pk>/inspection/report/", views.InspectionReportView.as_view(), name="br-transfer-report"
    ),
    path(
        "transfer-orders/<uuid:pk>/inspection/approve/",
        views.InspectionApproveView.as_view(),
        name="br-transfer-approve",
    ),
]
