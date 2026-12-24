"""br_items settings (docs/modules/br_items.md)."""

from core.settings_registry.registry import SettingDef, SettingType, register

CHAIN_PATTERN = r"(office_in_charge|sub_division|division|zone)(,(office_in_charge|sub_division|division|zone))*"

register(
    SettingDef(
        "br.chain.opening",
        SettingType.TEXT,
        "office_in_charge,sub_division",
        "Opening stock approval chain",
        "প্রারম্ভিক মজুদ অনুমোদনের ধারা",
        pattern=CHAIN_PATTERN,
        help_en="Comma-separated resolvers, in order.",
        help_bn="কমা দিয়ে আলাদা করা অনুমোদনকারী, ক্রমানুসারে।",
    ),
    SettingDef(
        "br.opening.rate_required",
        SettingType.BOOL,
        False,
        "Unit rate is required on opening stock lines",
        "প্রারম্ভিক মজুদের লাইনে একক মূল্য আবশ্যক",
    ),
    SettingDef(
        "br.opening.location",
        SettingType.TEXT,
        "",
        "Location code that receives the opening stock",
        "প্রারম্ভিক মজুদ গ্রহণের স্থানের কোড",
        help_en="Full code of a location in the store. Empty or not found: the store's oldest active location.",
        help_bn="স্টোরের একটি স্থানের পূর্ণ কোড। ফাঁকা (বা স্টোরে না পেলে): সবচেয়ে পুরনো সক্রিয় স্থান।",
    ),
    SettingDef(
        "br.stock.over_sanction_warn",
        SettingType.BOOL,
        True,
        "Warn above the sanction scale",
        "অনুমোদিত স্কেলের বেশি হলে সতর্কতা",
    ),
)
