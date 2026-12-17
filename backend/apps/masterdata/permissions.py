"""Permission codes of the master data app (3.1). `masterdata.item.view` is also the right to read units, categories,
types, brands and manufacturers: whoever may see items needs them for display. Item create/edit codes come with 3.2."""

from core.rbac.registry import PermissionDef, register

register(
    "masterdata",
    PermissionDef(
        "masterdata.item.view", "View items and their master data", "পণ্য ও এর মাস্টার ডেটা দেখা", alias="ITEM_VIEW"
    ),
    PermissionDef(
        "masterdata.uom.manage", "Manage units of measure and conversions", "পরিমাপের একক ও রূপান্তর ব্যবস্থাপনা"
    ),
    PermissionDef(
        "masterdata.category.manage",
        "Manage categories, item types, brands and manufacturers",
        "ক্যাটাগরি, পণ্যের ধরন, ব্র্যান্ড ও প্রস্তুতকারক ব্যবস্থাপনা",
    ),
)
