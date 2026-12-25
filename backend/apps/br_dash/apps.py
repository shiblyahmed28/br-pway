from uuid import UUID

from django.apps import AppConfig


class BrDashConfig(AppConfig):
    name = "apps.br_dash"
    label = "br_dash"
    verbose_name = "BR: Dashboards"

    def ready(self) -> None:
        from django.db.models.signals import post_save

        from apps.br_reports.models import MonthlyReturn
        from apps.workflow.models import ApprovalInstance
        from core.common import events

        from . import selectors

        def posted(*, transaction_id: UUID | str, **_: object) -> None:
            from apps.inventory.models import InventoryTransaction

            org = (
                InventoryTransaction.objects.filter(pk=transaction_id).values_list("organization_id", flat=True).first()
            )
            if org:
                selectors.bump(org)

        def changed(sender: object, instance: object, **_: object) -> None:
            selectors.bump(getattr(instance, "organization_id", None))

        events.subscribe("inventory.posted", posted)
        post_save.connect(changed, sender=MonthlyReturn, dispatch_uid="br-dash-bump-return")
        post_save.connect(changed, sender=ApprovalInstance, dispatch_uid="br-dash-bump-approval")
