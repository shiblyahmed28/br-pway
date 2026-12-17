"""Setting definitions of the master data app."""

from core.settings_registry.registry import SettingDef, SettingType, register

register(
    SettingDef(
        "masterdata.category_max_depth",
        SettingType.INT,
        6,
        "Deepest level of the category tree",
        "ক্যাটাগরি ট্রির সর্বোচ্চ স্তর",
        minimum=1,
        maximum=10,
    ),
)
