"""Setting definitions of the inventory app (5.1). `inventory.capacity_check` is declared by the warehouses app."""

from core.settings_registry.registry import Level, SettingDef, SettingType, register

register(
    SettingDef(
        "inventory.allow_negative_stock",
        SettingType.BOOL,
        False,
        "Allow a warehouse to go below zero stock (never for serialized items); each such posting is audited",
        "গুদামকে শূন্যের নিচে মজুত যেতে দেওয়া (সিরিয়ালযুক্ত পণ্যের ক্ষেত্রে কখনোই নয়); প্রতিটি পোস্টিং অডিট হয়",
        levels=frozenset({Level.SYSTEM, Level.ORGANIZATION, Level.WAREHOUSE}),
    ),
)
