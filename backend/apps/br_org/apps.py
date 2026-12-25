from django.apps import AppConfig


class BrOrgConfig(AppConfig):
    name = "apps.br_org"
    label = "br_org"
    verbose_name = "BR: Offices, organogram, posts, roles and scope"

    def ready(self) -> None:
        from django.db.models.signals import post_save

        from . import approvals, services_hrm, services_pictures

        approvals.register()
        services_pictures.register()
        post_save.connect(services_hrm.on_employee_saved, sender="br_org.Employee", dispatch_uid="br_org_language")
        from apps.inventory.services import posting

        from . import stock_gate

        posting.on_posted(stock_gate.on_posted)
