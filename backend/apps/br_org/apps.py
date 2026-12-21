from django.apps import AppConfig


class BrOrgConfig(AppConfig):
    name = "apps.br_org"
    label = "br_org"
    verbose_name = "BR: Offices, organogram, posts, roles and scope"

    def ready(self) -> None:
        from . import approvals

        approvals.register()
