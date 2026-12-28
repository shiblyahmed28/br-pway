from django.apps import AppConfig


class BrOrgConfig(AppConfig):
    name = "apps.br_org"
    label = "br_org"
    verbose_name = "BR: Offices, organogram, posts, roles and scope"

    def ready(self) -> None:
        from django.db.models.signals import post_save

        from core.settings_registry import registry as settings_registry

        from . import approvals, golive, naming, services_hrm, services_pictures

        approvals.register()
        services_pictures.register()
        post_save.connect(services_hrm.on_employee_saved, sender="br_org.Employee", dispatch_uid="br_org_language")
        from apps.inventory.services import posting

        posting.on_posted(golive.on_posted)
        settings_registry.register_follower(naming.FORMAT, naming.on_format_changed)
