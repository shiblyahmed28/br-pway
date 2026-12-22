"""br_store: the approval workflow of one store and one chain, kept for the core approval engine (D-BR-012).

The engine copies a workflow's steps into each approval it starts, so rewriting the steps for the next document does
not change one already waiting. The workflow row is locked while it is rewritten, so two submissions take turns.
Like 3.4 this writes the steps with core's `design._write_steps` (TODO review 3 S5)."""

from __future__ import annotations

from apps.br_org.models import Office
from apps.workflow.models import ApprovalWorkflow
from apps.workflow.services import design
from core.accounts.models import User
from core.organizations.models import Organization


def ensure_workflow(
    actor: User, organization: Organization, document_type: str, office: Office, chain: list[str], title_bn: str
) -> ApprovalWorkflow:
    name = f"BR {document_type}: {office.key}"
    workflow = (
        ApprovalWorkflow.objects.select_for_update()
        .filter(organization=organization, document_type=document_type, name_en=name)
        .first()
    )
    steps = [{"resolver": code} for code in chain]
    if workflow is None:
        workflow = ApprovalWorkflow.objects.create(
            organization=organization, document_type=document_type, name_en=name, name_bn=f"{title_bn}: {office.key}",
            priority=10, conditions={"warehouse_ids": [str(office.warehouse_id)]}, created_by=actor, updated_by=actor,
        )  # fmt: skip
        design._write_steps(organization, workflow, steps)
    else:
        if [s.resolver for s in workflow.steps.all()] != chain or not workflow.is_active:
            workflow.steps.all().delete()
            design._write_steps(organization, workflow, steps)
            workflow.is_active = True
            workflow.updated_by = actor
            workflow.save()
    return workflow
