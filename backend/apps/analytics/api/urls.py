from django.urls import path

from . import views

urlpatterns = [
    path("dashboards/", views.DashboardViewSet.as_view({"get": "list"}), name="dashboard-list"),
    path(
        "dashboards/<str:code>/layout/",
        views.DashboardViewSet.as_view({"patch": "save", "delete": "reset"}),
        name="dashboard-layout",
    ),
    path(
        "dashboards/<str:code>/role-layout/",
        views.DashboardViewSet.as_view({"patch": "save_role"}),
        name="dashboard-role-layout",
    ),
    path(
        "dashboard-widgets/<str:code>/data/", views.WidgetViewSet.as_view({"get": "data"}), name="dashboard-widget-data"
    ),
]
