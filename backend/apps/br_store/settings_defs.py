"""br_store settings (docs/modules/br_store.md). One store's own answer is a value of the
same setting for that store (11.3). Setting keys allow at most three dot-separated parts, so the
transaction type is joined with an underscore: `br.enforce.incharge_direct_out`."""

from apps.br_items.settings_defs import CHAIN_PATTERN
from core.settings_registry.registry import PER_STORE, SettingDef, SettingType, register

# txn type -> (English, Bangla); order as in the module doc. In-Charge approval is on for all but RETURN.
TXN_TYPES = {
    "req_issue": ("requisition issue", "চাহিদাপত্র অনুযায়ী ইস্যু"),
    "direct_out": ("direct stock out", "সরাসরি স্টক আউট"),
    "direct_in": ("direct stock in", "সরাসরি স্টক ইন"),
    "in_against_pr": ("stock in against a purchase requisition", "ক্রয় চাহিদা অনুযায়ী স্টক ইন"),
    "in_project": ("stock in from a project", "প্রকল্প থেকে স্টক ইন"),
    "in_contract": ("stock in from a contract", "চুক্তি থেকে স্টক ইন"),
    "in_section_rehab": ("stock in from section rehabilitation", "সেকশন পুনর্বাসন থেকে স্টক ইন"),
    "in_recovered": ("stock in of recovered material", "উদ্ধারকৃত মালের স্টক ইন"),
    "opening": ("opening stock", "প্রারম্ভিক মজুদ"),
    "damage": ("damage write-off", "ক্ষতি বাতিল"),
    "audit_adj": ("audit adjustment", "অডিট সমন্বয়"),
    "return": ("return", "ফেরত"),
    "transfer_dispatch": ("transfer dispatch", "স্থানান্তর প্রেরণ"),
    "pool_move": ("category move", "ক্যাটাগরি স্থানান্তর"),
}

# docs/WORKFLOW.md: the AEN/SAEN answers a damage report and a category move, with no check by the SSAE before (13.1)
NO_INCHARGE_STEP = frozenset({"return", "damage", "pool_move"})

for _txn, (_en, _bn) in TXN_TYPES.items():
    register(
        SettingDef(
            f"br.enforce.incharge_{_txn}",
            SettingType.BOOL,
            _txn not in NO_INCHARGE_STEP,
            f"Store In-Charge approval for {_en}",
            f"{_bn}: স্টোর ইনচার্জের অনুমোদন",
            levels=PER_STORE,
        )
    )

register(
    SettingDef(
        "br.enforce.inspection_transfer",
        SettingType.BOOL,
        False,
        "Inspect received transfers",
        "গৃহীত স্থানান্তর পরিদর্শন",
        levels=PER_STORE,
    ),
    SettingDef(
        "br.inspection.min_value",
        SettingType.INT,
        500000,
        "Inspect only above this value (BDT)",
        "এই মূল্যের উপরে হলেই পরিদর্শন (টাকা)",
        minimum=0,
        maximum=10**12,
    ),
    SettingDef(
        "br.approver.subdiv",
        SettingType.CHOICE,
        "either",
        "Sub-division approver",
        "উপ-বিভাগীয় অনুমোদনকারী",
        choices=("aen", "saen", "either"),
        levels=PER_STORE,
    ),
    SettingDef(
        "br.chain.over_limit",
        SettingType.TEXT,
        "",
        "Over-limit escalation chain",
        "সীমা অতিক্রমে অনুমোদনের ধারা",
        pattern=f"(|{CHAIN_PATTERN})",
        help_en="Empty: the tiers of each issue limit decide (4.1).",
        help_bn="খালি থাকলে প্রতিটি ইস্যু সীমার ধাপ প্রযোজ্য (৪.১)।",  # noqa: RUF001,
    ),
    SettingDef(
        "br.chain.damage",
        SettingType.TEXT,
        "sub_division",
        "Damage approval chain",
        "ক্ষতি বাতিলের অনুমোদনের ধারা",
        pattern=CHAIN_PATTERN,
    ),
    SettingDef(
        "br.chain.audit_adj",
        SettingType.TEXT,
        "office_in_charge,sub_division",
        "Audit adjustment approval chain",
        "অডিট সমন্বয়ের অনুমোদনের ধারা",
        pattern=CHAIN_PATTERN,
    ),
    *(
        SettingDef(key, SettingType.TEXT, default, en, bn, pattern=CHAIN_PATTERN)
        for key, default, en, bn in (
            ("br.chain.stock_in", "office_in_charge,sub_division", "Stock in approval chain", "স্টক ইন অনুমোদনের ধারা"),
            (
                "br.chain.pool_move",
                "sub_division",
                "Category move approval chain",
                "ক্যাটাগরি স্থানান্তরের অনুমোদনের ধারা",
            ),
            ("br.chain.reversal", "sub_division", "Reversal approval chain", "রিভার্সাল অনুমোদনের ধারা"),
        )
    ),
    SettingDef(
        "br.stock_in.rate_required",
        SettingType.BOOL,
        True,
        "Unit rate is required on stock in",
        "স্টক ইনে একক দর আবশ্যক",
    ),
    SettingDef(
        "br.recovery.remind_days",
        SettingType.INT,
        3,
        "Remind the store keeper about expected recovered material after this many days",
        "প্রত্যাশিত উদ্ধারকৃত মাল ফেরতের জন্য এত দিন পর স্টোর কিপারকে মনে করানো",
        minimum=1,
        maximum=365,
    ),
)
