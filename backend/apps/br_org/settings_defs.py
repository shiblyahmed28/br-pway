"""br_org settings (docs/modules/br_org.md). Loaded by core's autodiscovery of `settings_defs`."""

from core.settings_registry.registry import SettingDef, SettingType, register

register(
    SettingDef(
        "br.office.display_template",
        SettingType.TEXT,
        "SSAE/WAY {name}",
        "Office display name pattern",
        "অফিসের প্রদর্শন নামের ধরন",
        help_en="Use {name}. One pattern per office level is added with the organogram (1.1).",
        help_bn="{name} ব্যবহার করুন।",
    ),
    SettingDef(
        "br.role.name_pattern",
        SettingType.TEXT,
        "{post}-{code}",
        "Role naming pattern",
        "ভূমিকার নামের ধরন",
        help_en="Use {post} and {code}, for example SSAE-CML.",
        help_bn="{post} ও {code} ব্যবহার করুন, যেমন SSAE-CML।",
    ),
    SettingDef(
        "br.ui.default_theme",
        SettingType.CHOICE,
        "br-gov",
        "Default theme",
        "ডিফল্ট থিম",
        choices=("br-gov", "classic", "light", "dark", "green"),
    ),
)
