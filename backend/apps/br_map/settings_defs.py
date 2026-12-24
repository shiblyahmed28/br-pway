"""br_map settings (docs/modules/br_map.md)."""

from core.settings_registry.registry import SettingDef, SettingType, register

register(
    SettingDef(
        "br.map.default_view",
        SettingType.TEXT,
        "bangladesh",
        "Default map view",
        "মানচিত্রের ডিফল্ট দৃশ্য",
        help_en="`bangladesh` fits the whole country; or `lon,lat,zoom`, for example `91.2,23.5,8`.",
        help_bn="`bangladesh` সারা দেশ দেখায়; অথবা `lon,lat,zoom`।",
    ),
    SettingDef(
        "br.map.label_min_zoom",
        SettingType.TEXT,
        '{"major":6,"junction":8,"all":10}',
        "Zoom level at which labels appear",
        "যে জুম স্তরে লেবেল দেখা যাবে",
        help_en="JSON with major, junction and all.",
        help_bn="major, junction ও all সহ JSON।",
    ),
)
