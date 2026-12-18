"""Permission codes of the warehouses app (4.1). `warehouses.warehouse.view` also reads the locations and the level
names of a warehouse. `warehouses.policy.manage` (item-warehouse policies) arrives with 4.2."""

from core.rbac.registry import PermissionDef, register

register(
    "warehouses",
    PermissionDef(
        "warehouses.warehouse.view", "View warehouses and locations", "গুদাম ও অবস্থান দেখা", alias="WAREHOUSE_VIEW"
    ),
    PermissionDef("warehouses.warehouse.create", "Create warehouses", "গুদাম তৈরি", alias="WAREHOUSE_CREATE"),
    PermissionDef(
        "warehouses.warehouse.edit",
        "Edit, deactivate and reactivate warehouses",
        "গুদাম সম্পাদনা, নিষ্ক্রিয়করণ ও পুনরায় সক্রিয়করণ",
        alias="WAREHOUSE_EDIT",
    ),
    PermissionDef(
        "warehouses.location.manage",
        "Manage locations and their levels",
        "অবস্থান ও অবস্থানের স্তর ব্যবস্থাপনা",
    ),
)
