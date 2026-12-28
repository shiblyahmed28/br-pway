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
    """`link` is the first login or the forgotten password; both ask for the mobile number and a code."""
    bn = f"এই পাতায় আপনার মোবাইল নম্বর দিয়ে পাসওয়ার্ড ঠিক করুন, তারপর লগইন হবে:\n{link}"
    en = f"Choose your password on this page with your mobile number; you are logged in afterwards:\n{link}"
    if language == "bn":
        return "বিআর পি-ওয়ে এমএমএস: আপনার লগইন", f"{bn}\n\n{en}"
    return "BR P-Way MMS: your login", f"{en}\n\n{bn}"


def link_sms(link: str, language: str) -> str:
    if language == "bn":
        return f"BR P-Way: পাসওয়ার্ড তৈরি করুন {link}"
    return f"BR P-Way: choose your password {link}"
