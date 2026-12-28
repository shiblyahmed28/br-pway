# ruff: noqa: E501
"""br_org settings, and the master settings whose module is built in a later step (docs/modules/settings.md). The rows the
Admin sees are in `master_rows`. Loaded by core's autodiscovery of `settings_defs`."""

from core.settings_registry.registry import PER_STORE, SettingDef, SettingType, register

from . import master_rows  # noqa: F401  (registers the rows)

_KINDS = {
    "in_against_pr": ("stock in against a purchase requisition", "ক্রয় চাহিদা অনুযায়ী স্টক ইন"),
    "in_project": ("stock in from a project", "প্রকল্প থেকে স্টক ইন"),
    "in_contract": ("stock in from a contract", "চুক্তি থেকে স্টক ইন"),
    "in_section_rehab": ("stock in from section rehabilitation", "সেকশন পুনর্বাসন থেকে স্টক ইন"),
    "in_recovered": ("stock in of recovered material", "উদ্ধারকৃত মালের স্টক ইন"),
    "direct_in": ("direct stock in", "সরাসরি স্টক ইন"),
}
for _kind, (_en, _bn) in _KINDS.items():
    register(
        SettingDef(
            f"br.approval.{_kind}", SettingType.BOOL, True,
            f"AEN/SAEN approval for {_en}", f"{_bn}: এইএন/এসএইএন-এর অনুমোদন", levels=PER_STORE,
        )
    )  # fmt: skip


def _days(key: str, default: int, en: str, bn: str, *, low: int = 1, high: int = 365) -> SettingDef:
    return SettingDef(key, SettingType.INT, default, en, bn, minimum=low, maximum=high)


register(
    SettingDef(
        "br.approval.direct_out", SettingType.CHOICE, "above_limit",
        "AEN/SAEN approval of direct stock out", "সরাসরি স্টক আউটে এইএন/এসএইএন-এর অনুমোদন",
        levels=PER_STORE, choices=("never", "above_limit", "always"),
    ),
    SettingDef(
        "br.approval.den_large_excess", SettingType.BOOL, False,
        "Extra DEN step for large excess", "সীমার অনেক বেশি হলে ডিইএন-এর অতিরিক্ত ধাপ",
    ),
    SettingDef(
        "br.approval.large_excess_times", SettingType.INT, 3,
        "How many times the limit counts as a large excess", "সীমার কত গুণের বেশি হলে তা অনেক বেশি ধরা হবে", minimum=1, maximum=100,
    ),
    _days("br.approval.reminder_days", 1, "Days until an approver is reminded", "কত দিন পর অনুমোদনকারীকে মনে করানো হবে"),
    _days("br.approval.den_after_days", 3, "Days until the DEN may decide too", "কত দিন পর ডিইএন-ও সিদ্ধান্ত দিতে পারবেন"),
    *(
        SettingDef(
            f"br.sanction.{code}", SettingType.INT, default,
            f"Sanction scale, {en}", f"অনুমোদিত স্কেল, {bn}", levels=PER_STORE, minimum=0, maximum=100000,
        )
        for code, default, en, bn in (("new", 65, "new", "নতুন"), ("sh", 60, "S/H", "এস/এইচ"), ("us", 50, "U/S", "ইউ/এস"))
    ),
    _days("br.login.phone_days", 30, "Days until the phone app asks for a code again", "কত দিন পর ফোনের অ্যাপ আবার কোড চাইবে"),
    SettingDef(
        "br.login.web_otp", SettingType.CHOICE, "every_login",
        "When the website asks for the OTP", "ওয়েবসাইট কখন ওটিপি চাইবে", choices=("every_login", "new_browser"),
    ),
    _days("br.login.browser_days", 30, "Days until a known browser needs a code again", "কত দিন পর চেনা ব্রাউজারে আবার কোড লাগবে"),
    SettingDef(
        "br.login.codes_per_number", SettingType.INT, 5, "Codes one mobile number may ask for in 10 minutes",
        "একটি মোবাইল নম্বর ১০ মিনিটে কতবার কোড চাইতে পারবে", minimum=2, maximum=20,
    ),
    SettingDef(
        "br.login.tries_per_address", SettingType.INT, 200, "Logins from one network address in 10 minutes",
        "একই নেটওয়ার্ক ঠিকানা থেকে ১০ মিনিটে কতবার লগইনের চেষ্টা করা যাবে", minimum=20, maximum=5000,
        help_en="A whole office can share one address. Keep it well above the number of people there.",
        help_bn="একটি অফিসের সবাই একই ঠিকানা ব্যবহার করতে পারেন। সংখ্যাটি সেখানকার লোকসংখ্যার চেয়ে অনেক বেশি রাখুন।",
    ),
    _days("br.entry.late_reason_days", 3, "Days after which a late entry needs a reason", "কত দিনের বেশি দেরি হলে কারণ লাগবে", low=0),
    SettingDef(
        "br.return.recipients", SettingType.MULTI_CHOICE, ["division", "hq", "sub_division", "zone"],
        "Who receives the monthly return", "মাসিক রিটার্ন কারা পাবেন", choices=("sub_division", "division", "zone", "hq"),
    ),
    SettingDef(
        "br.store.name_format", SettingType.TEXT, "SSAE/WAY-{name}",
        "Store name format", "স্টোরের নামের ধরন", pattern=r"[^{}]{0,40}\{name\}[^{}]{0,40}",
        help_en="{name} stands for the name of the store.", help_bn="{name} এর জায়গায় স্টোরের নাম বসবে।",
    ),
    SettingDef("br.challan.qr", SettingType.BOOL, True, "Print the QR code on the challan", "চালানে কিউআর কোড ছাপানো"),
    SettingDef(
        "br.app.oldest_version", SettingType.TEXT, "",
        "Oldest app version allowed", "অ্যাপের সবচেয়ে পুরোনো অনুমোদিত সংস্করণ", pattern=r"|\d{1,4}(\.\d{1,4}){1,2}",
        help_en="For example 1.4.0. Empty: only the latest version.", help_bn="যেমন 1.4.0। খালি রাখলে শুধু সর্বশেষ সংস্করণ চলবে।",
    ),
    SettingDef("br.summary.enabled", SettingType.BOOL, True, "Send the monthly summary by e-mail", "ইমেইলে মাসিক সারসংক্ষেপ পাঠানো"),
    _days("br.summary.day", 5, "Day of the month the summary is sent", "মাসের কোন তারিখে সারসংক্ষেপ পাঠানো হবে", high=28),
)  # fmt: skip
