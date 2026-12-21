"""br_transfer settings (docs/modules/br_transfer.md)."""

from core.settings_registry.registry import SettingDef, SettingType, register

register(
    SettingDef(
        "br.gatepass.on_dispatch", SettingType.BOOL, True, "Print a gate pass on dispatch", "প্রেরণের সময় গেট পাস ছাপা"
    ),
    SettingDef(
        "br.transfer.order_text_bn",
        SettingType.TEXT,
        "",
        "Transfer order wording (Bangla)",
        "স্থানান্তর আদেশের ভাষ্য (বাংলা)",
        help_en="TBD (ask): the sample wording is supplied with 5.1. Empty until then.",
        help_bn="৫.১-এ নমুনা ভাষ্য দেওয়া হবে।",
    ),
)
