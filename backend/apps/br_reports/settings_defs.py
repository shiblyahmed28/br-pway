"""br_reports settings (docs/modules/br_reports.md)."""

from apps.br_items.settings_defs import CHAIN_PATTERN
from core.settings_registry.registry import SettingDef, SettingType, register

register(
    SettingDef(
        "br.jobs.return_hour",
        SettingType.INT,
        6,
        "Hour (Dhaka) the monthly return job runs",
        "মাসিক রিটার্নের কাজ চলার ঘণ্টা (ঢাকা)",
        minimum=0,
        maximum=23,
    ),
    SettingDef(
        "br.jobs.report_hour",
        SettingType.INT,
        7,
        "Hour (Dhaka) scheduled reports are sent",
        "নির্ধারিত রিপোর্ট পাঠানোর ঘণ্টা (ঢাকা)",
        minimum=0,
        maximum=23,
    ),
    SettingDef(
        "br.return.draft_day",
        SettingType.INT,
        1,
        "Day the monthly return draft is made",
        "মাসিক রিটার্নের খসড়া তৈরির দিন",
        minimum=1,
        maximum=28,
    ),
    SettingDef(
        "br.return.due_day",
        SettingType.INT,
        20,
        "Due day of the next month",
        "পরবর্তী মাসের জমার শেষ দিন",
        minimum=1,
        maximum=28,
    ),
    SettingDef(
        "br.return.reminder_days_before",
        SettingType.INT,
        5,
        "Reminder days before the due day",
        "শেষ দিনের কত দিন আগে স্মরণ করানো",
        minimum=0,
        maximum=28,
    ),
    SettingDef(
        "br.return.send_not_submitted",
        SettingType.BOOL,
        True,
        "Send the draft automatically if not submitted",
        "জমা না দিলে খসড়া স্বয়ংক্রিয়ভাবে পাঠানো",
    ),
    SettingDef(
        "br.return.lock_on_submit", SettingType.BOOL, True, "Lock the month when submitted", "জমা দিলে মাস লক করা"
    ),
    SettingDef(
        "br.chain.return_reopen",
        SettingType.TEXT,
        "division",
        "Who approves re-opening a submitted return",
        "জমা দেওয়া রিটার্ন পুনরায় খোলার অনুমোদনকারী",
        pattern=CHAIN_PATTERN,
        help_en="Comma-separated resolvers, in order. Default: the DEN.",
        help_bn="কমা দিয়ে আলাদা করা অনুমোদনকারী, ক্রমানুসারে। ডিফল্ট: ডিইএন।",
    ),
)
