from django.apps import AppConfig


class BrItemsConfig(AppConfig):
    name = "apps.br_items"
    label = "br_items"
    verbose_name = "BR: BR item attributes and cleanup"

    def ready(self) -> None:
        from core.common import events

        from . import handlers, services_opening

        handlers.connect(events)
        services_opening.register()
