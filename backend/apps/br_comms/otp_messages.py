"""The wording of the code messages (bn and en). 2.3 moves these into the notification templates; until then they live
here. An SMS stays within one UCS-2 part (70 characters)."""

from __future__ import annotations

LABEL = {
    "LOGIN": ("sign-in", "লগইন"),
    "DIRECT_OUT": ("direct stock out", "সরাসরি স্টক আউট"),
    "REQ_COLLECT": ("collecting your requisition", "চাহিদার মাল সংগ্রহ"),
    "SET_PASSWORD": ("setting your password", "পাসওয়ার্ড নির্ধারণ"),
    "MOBILE_SIGNIN": ("mobile app sign-in", "মোবাইল অ্যাপে প্রবেশ"),
}
SMS_LABEL = {  # shorter, for the 70-character limit
    "LOGIN": "লগইন",
    "DIRECT_OUT": "স্টক আউট",
    "REQ_COLLECT": "মাল সংগ্রহ",
    "SET_PASSWORD": "পাসওয়ার্ড",
    "MOBILE_SIGNIN": "অ্যাপ প্রবেশ",
}


def email_text(purpose: str, code: str, minutes: int, language: str) -> tuple[str, str]:
    """(subject, body)."""
    en, bn = LABEL[purpose]
    if language == "bn":
        return (
            f"বিআর পি-ওয়ে এমএমএস: আপনার কোড {code}",
            f"{bn}-এর জন্য আপনার কোড: {code}\nকোডটি {minutes} মিনিট বৈধ। কাউকে জানাবেন না।\n\n"
            f"Your code for {en}: {code} (valid {minutes} minutes). Do not share it.",
        )
    return (
        f"BR P-Way MMS: your code {code}",
        f"Your code for {en}: {code}\nIt is valid for {minutes} minutes. Do not share it.\n\n"
        f"{bn}-এর জন্য আপনার কোড: {code}। {minutes} মিনিট বৈধ।",
    )


def sms_text(purpose: str, code: str, minutes: int, language: str) -> str:
    if language == "bn":
        return f"BR P-Way: {SMS_LABEL[purpose]} কোড {code}। {minutes} মিনিট বৈধ।"
    return f"BR P-Way code {code} ({LABEL[purpose][0]}). Valid {minutes} min."


def link_email(link: str, language: str) -> tuple[str, str]:
    """Until the set-password page is built in core (UPSTREAM-002) the mail names the sign-in page and its
    "Forgot password" link, so no link in it can lead nowhere (D-BR-048 (4))."""
    if language == "bn":
        return (
            "বিআর পি-ওয়ে এমএমএস: পাসওয়ার্ড নির্ধারণ করুন",
            f"আপনার অ্যাকাউন্ট তৈরি হয়েছে। সাইন-ইন পাতায় গিয়ে \"পাসওয়ার্ড ভুলে গেছেন\" চেপে পাসওয়ার্ড নির্ধারণ করুন:\n{link}\n\n"
            f"Your account is ready. On the sign-in page choose \"Forgot password\" to set your password:\n{link}",
        )
    return (
        "BR P-Way MMS: set your password",
        f"Your account is ready. On the sign-in page choose \"Forgot password\" to set your password:\n{link}\n\n"
        f"আপনার অ্যাকাউন্ট তৈরি হয়েছে। সাইন-ইন পাতায় \"পাসওয়ার্ড ভুলে গেছেন\" চাপুন:\n{link}",
    )


def link_sms(link: str, language: str) -> str:
    if language == "bn":
        return f"BR P-Way: সাইন-ইন পাতায় \"পাসওয়ার্ড ভুলে গেছেন\" চাপুন {link}"
    return f"BR P-Way: on the sign-in page choose Forgot password {link}"