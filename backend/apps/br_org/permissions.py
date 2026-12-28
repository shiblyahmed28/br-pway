"""br_org permission codes (docs/modules/br_org.md)."""

from core.rbac.registry import PermissionDef, register

register(
    "br_org",
    PermissionDef("br.org.view", "View the organogram and office cards", "অর্গানোগ্রাম ও অফিস কার্ড দেখা"),
    PermissionDef(
        "br.org.manage",
        "Add, edit, move or deactivate offices",
        "অফিস যোগ, সম্পাদনা, স্থানান্তর বা নিষ্ক্রিয়",
        sensitive=True,
    ),
    PermissionDef(
        "br.roles.manage",
        "Manage office roles, scope and assignments",
        "অফিসের ভূমিকা, এলাকা ও দায়িত্ব ব্যবস্থাপনা",
        sensitive=True,
    ),
    PermissionDef(
        "br.acting.manage",
        "Name an acting person for a post of the office below",
        "নিচের অফিসের পদে ভারপ্রাপ্ত ব্যক্তি নির্ধারণ",
    ),
    PermissionDef(
        "br.hrm.manage", "Manage employees, sections, gangs and logins", "কর্মচারী, শাখা, গ্যাং ও লগইন ব্যবস্থাপনা"
    ),
    PermissionDef(
        "br.hrm.manage_own",
        "Manage employees, sections and gangs of the offices in own scope (no logins)",
        "নিজের এলাকার কর্মচারী, শাখা ও গ্যাং ব্যবস্থাপনা (লগইন ছাড়া)",
    ),
)
