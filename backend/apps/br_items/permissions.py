"""br_items permission codes (docs/modules/br_items.md)."""

from core.rbac.registry import PermissionDef, register

register(
    "br_items",
    PermissionDef(
        "br.items.manage",
        "Manage item master, clean-up, reorder and sanction",
        "আইটেম মাস্টার, পরিষ্কার, রিঅর্ডার ও স্যাংশন ব্যবস্থাপনা",
    ),
    PermissionDef("br.items.view", "View the item list (read only)", "আইটেম তালিকা দেখা (শুধু পড়া)"),
    PermissionDef("br.opening.enter", "Enter opening stock", "প্রারম্ভিক মজুদ এন্ট্রি"),
    PermissionDef("br.opening.approve", "Approve and lock opening stock", "প্রারম্ভিক মজুদ অনুমোদন ও লক"),
)
