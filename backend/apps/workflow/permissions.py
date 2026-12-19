"""Permission codes of the workflow app. Requisition, entitlement and custody codes arrive with their screens (9.3,
9.6). Who may *approve* is not a code of this app: it is the document type's own permission (D-080)."""

from core.rbac.registry import PermissionDef, register

register(
    "workflow",
    PermissionDef("workflow.approval.manage", "Design approval chains", "অনুমোদন ধাপ নির্ধারণ", sensitive=True),
)
