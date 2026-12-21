"""br_purchase permission codes (docs/modules/br_purchase.md)."""

from core.rbac.registry import PermissionDef, register

register(
    "br_purchase",
    PermissionDef("br.pr.create", "Create purchase requisitions", "ক্রয় চাহিদা তৈরি"),
    PermissionDef("br.pr.approve", "Approve purchase requisitions", "ক্রয় চাহিদা অনুমোদন"),
    PermissionDef("br.pr.view", "View purchase requisitions", "ক্রয় চাহিদা দেখা"),
)
