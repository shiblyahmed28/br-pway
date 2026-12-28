"""br_comms settings (docs/modules/br_comms.md)."""

from core.settings_registry.registry import PER_STORE, SettingDef, SettingType, register

register(
    SettingDef("br.otp.login_enabled", SettingType.BOOL, True, "Ask for an OTP at sign-in", "সাইন-ইনে ওটিপি চাওয়া"),
    SettingDef(
        "br.otp.channel",
        SettingType.CHOICE,
        "email",
        "OTP channel",
        "ওটিপির মাধ্যম",
        choices=("email", "sms", "both", "user_choice"),
    ),
    SettingDef(
        "br.otp.direct_out_enabled",
        SettingType.BOOL,
        True,
        "Ask for an OTP before direct stock out",
        "সরাসরি স্টক আউটের আগে ওটিপি চাওয়া",
    ),
    SettingDef(
        "br.otp.direct_out_recipient",
        SettingType.CHOICE,
        "issuer",
        "Who receives the direct stock out OTP",
        "সরাসরি স্টক আউটের ওটিপি কে পাবেন",
        choices=("issuer", "receiver", "both", "incharge"),
        levels=PER_STORE,
    ),
    SettingDef(
        "br.otp.req_collect_enabled",
        SettingType.BOOL,
        True,
        "Ask for an OTP when a requester collects items",
        "চাহিদার মাল সংগ্রহের সময় ওটিপি চাওয়া",
    ),
    SettingDef(
        "br.otp.mobile_signin_enabled",
        SettingType.BOOL,
        True,
        "Sign in to the mobile app with an OTP",
        "মোবাইল অ্যাপে ওটিপি দিয়ে প্রবেশ",
    ),
    SettingDef(
        "br.notify.body_retention_days",
        SettingType.INT,
        180,
        "Days to keep the text of notifications (0 keeps it)",
        "বিজ্ঞপ্তির লেখা কত দিন রাখা হবে (শূন্য হলে রেখে দেওয়া হবে)",
        minimum=0,
        maximum=3650,
    ),
    SettingDef(
        "br.email.daily_cap",
        SettingType.INT,
        450,
        "Emails per day (Gmail guard)",
        "দিনে সর্বোচ্চ ইমেইল (জিমেইল সীমা)",
        minimum=1,
        maximum=100000,
    ),
    SettingDef(
        "br.sms.sender",
        SettingType.TEXT,
        "BR PWAY",
        "SMS masked sender (up to 11 characters)",
        "এসএমএস প্রেরকের নাম (সর্বোচ্চ ১১ অক্ষর)",
        pattern=r"[A-Za-z0-9 ]{1,11}",
    ),
)
