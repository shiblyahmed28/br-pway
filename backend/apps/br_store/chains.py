"""br_store: the approval workflow of one store and one chain, kept for the core approval engine (D-BR-012).

The engine copies a workflow's steps into each approval it starts, so rewriting the steps for the next document does
not change one already waiting. Core's `design.ensure_workflow` locks the workflow row while it is rewritten (so two
submissions take turns), writes an audit entry when the chain changed, and writes nothing when it did not."""

from __future__ import annotations

from typing import Any, cast

from apps.br_org.models import Office
from apps.workflow.models import ApprovalWorkflow
from apps.workflow.services import design
from core.accounts.models import User
from core.organizations.models import Organization

# the engine finds a store's workflow by this name: opening stock keeps the one it was made with in the first build
_NAMES = {"br_opening": "opening stock"}


def ensure_workflow(
    actor: User, organization: Organization, document_type: str, office: Office, chain: list[str], title_bn: str
) -> ApprovalWorkflow:
    return design.ensure_workflow(
        actor,
        organization,
        document_type=document_type,
        name_en=f"BR {_NAMES.get(document_type, document_type)}: {office.key}",
        name_bn=f"{title_bn}: {office.key}",
        warehouse_id=cast(Any, office.warehouse_id),  # a store always has one
        steps=[{"resolver": code} for code in chain],
        source="br_store.chains",
    )
