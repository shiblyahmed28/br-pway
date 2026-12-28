from django.apps import AppConfig


class BrItemsConfig(AppConfig):
    name = "apps.br_items"
    label = "br_items"
    verbose_name = "BR: BR item attributes and cleanup"

    def ready(self) -> None:
        from apps.br_org import golive
        from core.common import events

        from . import handlers, services_opening

        handlers.connect(events)
        services_opening.register()
        golive.register_check(
            golive.Check("opening", "Opening stock approved", "প্রারম্ভিক মজুদ অনুমোদিত", services_opening.is_approved)
        )
