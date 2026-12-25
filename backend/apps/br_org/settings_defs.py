"""br_org settings (docs/modules/br_org.md). Loaded by core's autodiscovery of `settings_defs`."""

from core.settings_registry.registry import SettingDef, SettingType, register

register(
    SettingDef(
        "br.ui.default_theme",
        SettingType.CHOICE,
        "br-gov",
        "Default theme",
        "ডিফল্ট থিম",
        choices=("br-gov", "classic", "light", "dark", "green"),
    ),
)
