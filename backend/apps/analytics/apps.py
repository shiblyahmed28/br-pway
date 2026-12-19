from django.apps import AppConfig


class AnalyticsConfig(AppConfig):
    name = "apps.analytics"
    label = "analytics"
    verbose_name = "Dashboards and reports"

    def ready(self) -> None:
        from .reports import stock  # noqa: F401  (registers the report definitions)
