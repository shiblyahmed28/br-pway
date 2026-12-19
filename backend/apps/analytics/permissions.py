"""Permission codes of dashboards (8.1). Report and snapshot codes are registered by the sub-phases that build them."""

from core.rbac.registry import PermissionDef, register

register(
    "analytics",
    PermissionDef("analytics.dashboard.view", "See the operational dashboard", "কার্যক্রমের ড্যাশবোর্ড দেখা"),
    PermissionDef(
        "analytics.dashboard.management_view", "See the management dashboard", "ব্যবস্থাপনার ড্যাশবোর্ড দেখা"
    ),
    PermissionDef("analytics.dashboard.manage", "Set the dashboard layout of a role", "ভূমিকার ড্যাশবোর্ড সাজানো"),
)
