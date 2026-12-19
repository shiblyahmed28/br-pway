"""Settings of the report engine (8.3)."""

from __future__ import annotations

from core.settings_registry.registry import SettingDef, SettingType, register

register(
    SettingDef(
        "analytics.report_async_rows",
        SettingType.INT,
        5000,
        "A report with more rows than this is made in the background and announced when it is ready",
        "এর চেয়ে বেশি সারির প্রতিবেদন পেছনে তৈরি হয় এবং প্রস্তুত হলে জানানো হয়",
        minimum=1,
    ),
    SettingDef(
        "analytics.report_pdf_pages",
        SettingType.INT,
        20,
        "A PDF expected to run to more pages than this is made in the background",
        "এর চেয়ে বেশি পৃষ্ঠার পিডিএফ পেছনে তৈরি হয়",
        minimum=1,
    ),
)
