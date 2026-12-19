"""Permission codes of the workflow app. Custody arrives with 9.6. Who may *approve* an adjustment or a transfer is
not a code of this app: it is the document type's own permission (D-080)."""

from core.rbac.registry import PermissionDef, register

register(
    "workflow",
    PermissionDef("workflow.requisition.create", "Request items from a store", "ভান্ডার থেকে পণ্য চাওয়া"),
    PermissionDef("workflow.requisition.view", "View requisitions", "রিকুইজিশন দেখা"),
    PermissionDef("workflow.requisition.approve", "Approve requisitions", "রিকুইজিশন অনুমোদন"),
    PermissionDef("workflow.requisition.issue", "Issue against requisitions", "রিকুইজিশনের বিপরীতে প্রদান"),
    PermissionDef("workflow.requisition.view_all", "View all requisitions in scope", "পরিধির সব রিকুইজিশন দেখা"),
    PermissionDef("workflow.approval.manage", "Design approval chains", "অনুমোদন ধাপ নির্ধারণ", sensitive=True),
    PermissionDef(
        "workflow.entitlement.manage", "Manage entitlement rules", "প্রাপ্যতার নিয়ম নির্ধারণ", sensitive=True
    ),
)
