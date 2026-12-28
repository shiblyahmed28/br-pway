"""What the login answers. No answer tells whether a mobile number exists."""

from __future__ import annotations

from core.common.exceptions import ApiError


def seconds(error: ApiError, left: int) -> ApiError:
    error.details = [{"field": "retry_after", "code": "wait", "message": str(max(1, left))}]
    return error


class LoginInvalid(ApiError):
    status_code = 400
    code = "login_invalid"
    default_message = "The mobile number or the password is wrong. On your first login, choose “First login”."
    default_message_bn = "মোবাইল নম্বর বা পাসওয়ার্ড ভুল। প্রথমবার হলে “প্রথম লগইন” বেছে নিন।"


class CodeInvalid(ApiError):
    status_code = 400
    code = "code_invalid"
    default_message = "The code is wrong."
    default_message_bn = "কোডটি ভুল।"


class CodeExpired(ApiError):
    status_code = 400
    code = "code_expired"
    default_message = "The code is no longer valid. Ask for a new one."
    default_message_bn = "কোডের মেয়াদ শেষ। নতুন কোড চান।"


class TicketInvalid(ApiError):
    status_code = 400
    code = "login_restart"
    default_message = "This login took too long or was already used. Start again."
    default_message_bn = "এই লগইনের সময় শেষ অথবা এটি আগেই ব্যবহার হয়েছে। আবার শুরু করুন।"


class LoginLocked(ApiError):
    status_code = 429
    code = "login_locked"
    default_message = "Too many wrong tries. The login is locked for 15 minutes."
    default_message_bn = "অনেকবার ভুল হয়েছে। লগইন ১৫ মিনিটের জন্য বন্ধ।"


class TooMany(ApiError):
    status_code = 429
    code = "login_too_many"
    default_message = "Too many tries. Wait a little and try again."
    default_message_bn = "অনেকবার চেষ্টা হয়েছে। একটু অপেক্ষা করে আবার চেষ্টা করুন।"


class TooSoon(TooMany):
    code = "login_code_wait"
    default_message = "A code was sent a moment ago. Wait before asking for a new one."
    default_message_bn = "একটু আগে কোড পাঠানো হয়েছে। নতুন কোড চাইতে অপেক্ষা করুন।"


class SessionEnded(ApiError):
    """The phone has to log in with a code again; the website shows its login page."""

    status_code = 401
    code = "session_ended"
    default_message = "The session has ended. Log in again."
    default_message_bn = "সেশন শেষ হয়েছে। আবার লগইন করুন।"


class CsrfFailed(ApiError):
    status_code = 403
    code = "csrf_failed"
    default_message = "The page is out of date. Load it again."
    default_message_bn = "পাতাটি পুরোনো হয়ে গেছে। আবার লোড করুন।"
