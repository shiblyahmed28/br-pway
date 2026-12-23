from django.apps import AppConfig


class BrReportsConfig(AppConfig):
    name = "apps.br_reports"
    label = "br_reports"
    verbose_name = "BR: BR reports, challans and the B.R.E/1730 return"

    def ready(self) -> None:
        from . import reports_stock, reports_tx, services, services_schedule  # noqa: F401

        services.register()
        services_schedule.register()
