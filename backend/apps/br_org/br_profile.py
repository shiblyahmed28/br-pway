"""BR's defaults, as data (applied by `services.apply_br_defaults`, command `br_setup`)."""

ORG_CODE = "BR"
ORG_FIELDS = {
    "name_en": "Bangladesh Railway",
    "name_bn": "বাংলাদেশ রেলওয়ে",
    "default_language": "bn",
    "timezone": "Asia/Dhaka",
    "base_currency": "BDT",
    "brand_color": "#006A4E",
}
THEME_KEY, THEME_VALUE = "br.ui.default_theme", "br-gov"

# Modules of the base that BR does not use. Off for the BR organization. Not listed (left at their default):
# gate_pass, condemnation (BR builds its own gate pass and damage flows on them), sms (BR uses the SMS adapter).
MODULES_OFF = ("procurement", "outbound", "custody", "rfid", "ble", "ai")

# Terminology: kind -> (singular en, plural en, bn). The keys are those of the web app (`namespace:path`).
# BR's own pages carry BR's words themselves.
KINDS = {
    "warehouse": ("SSAE/WAY", "SSAE/WAY", "SSAE/WAY"),
}
# (i18n key, kind, plural?)
TERM_KEYS = (("settings:numbering.warehouse", "warehouse", False),)


def terms() -> list[tuple[str, str, str]]:
    """(key, text_en, text_bn) for every override."""
    out = []
    for key, kind, plural in TERM_KEYS:
        singular_en, plural_en, bn = KINDS[kind]
        out.append((key, plural_en if plural else singular_en, bn))
    return out
