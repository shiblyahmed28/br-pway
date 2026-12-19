from django.urls import path

from . import views

urlpatterns = [
    path(
        "label-templates/",
        views.TemplateViewSet.as_view({"get": "list", "post": "create"}),
        name="label-template-list",
    ),
    path(
        "label-templates/<uuid:pk>/",
        views.TemplateViewSet.as_view({"get": "retrieve", "patch": "partial_update"}),
        name="label-template-detail",
    ),
    path("scan/resolve/", views.ScanViewSet.as_view({"post": "resolve"}), name="scan-resolve"),
    path("labels/print/", views.LabelViewSet.as_view({"post": "print_labels"}), name="label-print"),
    path("labels/preview/", views.LabelViewSet.as_view({"post": "preview"}), name="label-preview"),
    path("labels/jobs/", views.JobViewSet.as_view({"get": "list"}), name="label-job-list"),
]
