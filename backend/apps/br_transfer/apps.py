from django.apps import AppConfig


class BrTransferConfig(AppConfig):
    name = "apps.br_transfer"
    label = "br_transfer"
    verbose_name = "BR: Inter-office transfers"

    def ready(self) -> None:
        from . import services_arrival

        services_arrival.register()
