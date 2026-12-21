"""br_purchase settings (docs/modules/br_purchase.md)."""

from apps.br_items.settings_defs import CHAIN_PATTERN
from core.settings_registry.registry import SettingDef, SettingType, register

register(
    SettingDef(
        "br.chain.pr",
        SettingType.TEXT,
        "sub_division,division",
        "Purchase requisition approval chain",
        "ক্রয় চাহিদার অনুমোদনের ধারা",
        pattern=CHAIN_PATTERN,
        help_en="Comma-separated resolvers, in order.",
        help_bn="কমা দিয়ে আলাদা করা অনুমোদনকারী, ক্রমানুসারে।",
    ),
    SettingDef(
        "br.pr.ce_threshold",
        SettingType.INT,
        2000000,
        "Value above which the CE approves (BDT)",
        "যে মূল্যের উপরে সিই অনুমোদন করবেন (টাকা)",
        minimum=0,
        maximum=10**12,
    ),
)
