from django.apps import AppConfig


class AnalyticsConfig(AppConfig):
    """Tables only: the base dashboards and reports were removed (11.2); BR has `br_dash` and `br_reports`. The app
    stays for its migrations."""

    name = "apps.analytics"
    label = "analytics"
    verbose_name = "Dashboards and reports"
