from typing import Any

from django.urls import path

from . import views

_item: Any = {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}

urlpatterns = [
    path(
        "approval-workflows/",
        views.WorkflowViewSet.as_view({"get": "list", "post": "create"}),
        name="approval-workflow-list",
    ),
    path(
        "approval-workflows/preview/",
        views.WorkflowViewSet.as_view({"post": "preview"}),
        name="approval-workflow-preview",
    ),
    path("approval-workflows/<uuid:pk>/", views.WorkflowViewSet.as_view(_item), name="approval-workflow-detail"),
    path(
        "approval-workflows/<uuid:pk>/reactivate/",
        views.WorkflowViewSet.as_view({"post": "reactivate"}),
        name="approval-workflow-reactivate",
    ),
    path("approvals/", views.ApprovalViewSet.as_view({"post": "create"}), name="approval-list"),
    path("approvals/inbox/", views.ApprovalViewSet.as_view({"get": "inbox"}), name="approval-inbox"),
    path("approvals/document/", views.ApprovalViewSet.as_view({"get": "document"}), name="approval-document"),
    path("approvals/<uuid:pk>/", views.ApprovalViewSet.as_view({"get": "retrieve"}), name="approval-detail"),
    path("approvals/<uuid:pk>/act/", views.ApprovalViewSet.as_view({"post": "act"}), name="approval-act"),
]
