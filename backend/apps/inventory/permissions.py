"""Permission codes of the inventory app. The document and ledger codes of docs/modules/rbac.md are registered by the
sub-phases that build their endpoints (5.5, 6.x)."""

from core.rbac.registry import PermissionDef, register

register(
    "inventory",
    PermissionDef(
        "inventory.stock.view_value", "View stock values and costs", "মজুতের মূল্য ও দর দেখা", sensitive=True
    ),
)
