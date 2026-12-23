from django.apps import AppConfig


class BrMapConfig(AppConfig):
    name = "apps.br_map"
    label = "br_map"
    verbose_name = "BR: Rail map"

    def ready(self) -> None:
        from . import owners

        owners.register_all()
