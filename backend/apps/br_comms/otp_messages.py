"""The wording of the code messages (bn and en). 2.3 moves these into the notification templates; until then they live
here. An SMS stays within one UCS-2 part (70 characters); the code of a stock out also says what it confirms (`about`)
and may take three."""

from __future__ import annotations

from core.common.digits import bangla_digits

LABEL = {
    "LOGIN": ("sign-in", "লগইন"),
    "DIRECT_OUT": ("direct stock out", "সরাসরি স্টক আউট"),
    "REQ_COLLECT": ("stock out against a requisition", "চাহিদাপত্রের স্টক আউট"),
    "TRANSFER_OUT": ("transfer to another store", "অন্য স্টোরে স্থানান্তর"),
    "SET_PASSWORD": ("setting your password", "পাসওয়ার্ড নির্ধারণ"),
    "MOBILE_SIGNIN": ("mobile app sign-in", "মোবাইল অ্যাপে প্রবেশ"),
}
SMS_LABEL = {  # shorter, for the 70-character limit
    "LOGIN": "লগইন",
    "DIRECT_OUT": "স্টক আউট",
    "REQ_COLLECT": "স্টক আউট",
    "TRANSFER_OUT": "স্থানান্তর",
    "SET_PASSWORD": "পাসওয়ার্ড",
    "MOBILE_SIGNIN": "অ্যাপ প্রবেশ",
}


CONFIRM = {
    "Do not share it.": "Tell it to the storekeeper only if you agree to this stock out.",
    "কাউকে জানাবেন না।": "এই মাল দিতে রাজি থাকলে তবেই কোডটি স্টোর কিপারকে বলুন।",
}


def email_text(purpose: str, code: str, minutes: int, language: str, about: str = "") -> tuple[str, str]:
    """(subject, body)."""
    en, bn = LABEL[purpose]
    if about:
        subject, body = email_text(purpose, code, minutes, language)
        first, _, rest = body.partition("\n")
        for keep, tell in CONFIRM.items():  # this code is there to be told, unlike all the others
            rest = rest.replace(keep, tell)
        return subject, f"{first}\n{about}\n{rest}"
    if language == "bn":
        return (
            f"বিআর পি-ওয়ে এমএমএস: আপনার কোড {code}",
            f"{bn}-এর জন্য আপনার কোড: {code}\nকোডটি {bangla_digits(str(minutes))} মিনিট বৈধ। কাউকে জানাবেন না।\n\n"
            f"Your code for {en}: {code} (valid {minutes} minutes). Do not share it.",
        )
    return (
        f"BR P-Way MMS: your code {code}",
        f"Your code for {en}: {code}\nIt is valid for {minutes} minutes. Do not share it.\n\n"
        f"{bn}-এর জন্য আপনার কোড: {code}। {bangla_digits(str(minutes))} মিনিট বৈধ।",
    )


ABOUT_MAX = 130  # with the rest of the text three UCS-2 parts


def sms_text(purpose: str, code: str, minutes: int, language: str, about: str = "") -> str:
    if about:
        short = about if len(about) <= ABOUT_MAX else f"{about[: ABOUT_MAX - 1]}…"
        return f"{sms_text(purpose, code, minutes, language)} {short}"
    if language == "bn":
        return f"BR P-Way: {SMS_LABEL[purpose]} কোড {code}। {bangla_digits(str(minutes))} মিনিট বৈধ।"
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
