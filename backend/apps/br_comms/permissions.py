"""br_comms permission codes (docs/modules/br_comms.md)."""

from core.rbac.registry import PermissionDef, register

register(
    "br_comms",
    PermissionDef(
        "br.notify.manage", "Manage notification matrix and templates", "বিজ্ঞপ্তি ম্যাট্রিক্স ও টেমপ্লেট ব্যবস্থাপনা"
    ),
    PermissionDef("br.notify.log", "View delivery log and mock SMS outbox", "বিতরণ লগ ও মক এসএমএস আউটবক্স দেখা"),
)
