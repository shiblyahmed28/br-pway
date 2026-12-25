from django.apps import AppConfig


class BrOrgConfig(AppConfig):
    name = "apps.br_org"
    label = "br_org"
    verbose_name = "BR: Offices, organogram, posts, roles and scope"

    def ready(self) -> None:
        from . import approvals, services_pictures

        approvals.register()
        services_pictures.register()
        from apps.inventory.services import posting

        from . import stock_gate

        posting.on_posted(stock_gate.on_posted)
