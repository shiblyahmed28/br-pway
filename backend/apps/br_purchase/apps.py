from django.apps import AppConfig


class BrPurchaseConfig(AppConfig):
    name = "apps.br_purchase"
    label = "br_purchase"
    verbose_name = "BR: Purchase requisitions"

    def ready(self) -> None:
        from . import services

        services.register()
