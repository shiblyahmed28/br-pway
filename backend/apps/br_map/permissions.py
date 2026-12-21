"""br_map permission codes (docs/modules/br_map.md)."""

from core.rbac.registry import PermissionDef, register

register(
    "br_map",
    PermissionDef("br.map.view", "View the rail map", "রেল মানচিত্র দেখা"),
    PermissionDef("br.map.edit", "Edit map details and attachments", "মানচিত্রের তথ্য ও সংযুক্তি সম্পাদনা"),
)
