from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("docs/issue/<uuid:pk>/challan.pdf", views.IssueChallanView.as_view(), name="br-issue-challan"),
    path("docs/transfer/<uuid:pk>/<str:kind>.pdf", views.TransferPaperView.as_view(), name="br-transfer-paper"),
    path("reports/bre1730/", views.Bre1730View.as_view(), name="br-bre1730"),
    path("verify/challan/<str:code>/", views.VerifyChallanView.as_view(), name="br-verify-challan"),
]
