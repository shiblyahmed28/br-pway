"""br_reports settings (docs/modules/br_reports.md)."""

from core.settings_registry.registry import SettingDef, SettingType, register

register(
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
)
