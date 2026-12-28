from django.apps import AppConfig


class WorkflowConfig(AppConfig):
    name = "apps.workflow"
    label = "workflow"
    verbose_name = "Workflow"

    def ready(self) -> None:
        from core.files import owners

        from . import requisition_type, selectors

        requisition_type.register()
        owners.register(
            "workflow.requisition", selectors.requisition_owner, view_permission="workflow.requisition.view"
        )
