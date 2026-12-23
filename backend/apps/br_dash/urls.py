from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("dashboard/<str:kind>/", views.DashboardView.as_view(), name="br-dashboard"),
]
