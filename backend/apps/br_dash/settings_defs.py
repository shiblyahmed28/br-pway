"""br_dash settings (docs/modules/br_dash.md). The mobile app's setting lives here too: it only shows the mini dashboard
(docs/modules/br_mobile.md; there is no `br_mobile` backend app)."""

from core.settings_registry.registry import PER_STORE, SettingDef, SettingType, register

register(
    SettingDef(
        "br.dead_stock.months",
        SettingType.INT,
        12,
        "Dead stock after (months without movement)",
        "অচল মজুদ (কত মাস নড়াচড়া নেই)",
        minimum=1,
        maximum=120,
    ),
    SettingDef(
        "br.value.grade_factor",
        SettingType.TEXT,
        '{"NEW":1,"SH":0.6,"US":0.2}',
        "Value factor per grade (rules every stock value)",
        "অবস্থা অনুযায়ী মূল্য গুণক (সব মজুদ মূল্যে প্রযোজ্য)",
        help_en="JSON with the grade codes NEW, SH and US.",
        help_bn="NEW, SH, US কোডসহ JSON।",
    ),
    SettingDef(
        "br.mobile.show_qty",
        SettingType.BOOL,
        False,
        "Show stock quantity to requesters on mobile",
        "মোবাইলে চাহিদাকারীকে মজুদের পরিমাণ দেখানো",
        levels=PER_STORE,
    ),
)
