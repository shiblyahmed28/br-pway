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

register(
    SettingDef(
        "valuation.average_scope",
        SettingType.CHOICE,
        "ORGANIZATION",
        "One average cost (or FIFO queue) per item for the whole organization, or one per warehouse",
        "প্রতিটি পণ্যের গড় দর (বা FIFO সারি) পুরো প্রতিষ্ঠানে একটি, না প্রতি গুদামে আলাদা",
        levels=frozenset({Level.ORGANIZATION}),  # no system default to change under organizations that have stock
        choices=("ORGANIZATION", "WAREHOUSE"),
    ),
)
