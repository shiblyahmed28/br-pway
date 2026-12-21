"""br_comms errors. A wrong code is NOT raised: the view answers it, so nothing around the attempt counter can undo
it (a service that raises inside `transaction.atomic()` rolls its own writes back)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from core.common.exceptions import ApiError

if TYPE_CHECKING:  # imported lazily below: this module is loaded while DRF's settings are still being read
    from rest_framework.request import Request
    from rest_framework.response import Response


class OtpRequired(ApiError):
    """The sign-in has not passed the OTP gate. 403, not 401: the web client signs the user out on any 401."""

    status_code = 403
    code = "otp_required"
    default_message = "Enter the code we sent you to continue."
    default_message_bn = "চালিয়ে যেতে আমাদের পাঠানো কোডটি দিন।"


class OtpLocked(ApiError):
    status_code = 403
    code = "otp_locked"
    default_message = "This account is locked after failed codes. Ask an administrator to unlock it."
    default_message_bn = "ভুল কোডের কারণে অ্যাকাউন্টটি বন্ধ। প্রশাসককে খুলে দিতে বলুন।"


class OtpInvalid(ApiError):
    status_code = 400
    code = "otp_invalid"
    default_message = "The code is wrong or no longer valid."
    default_message_bn = "কোডটি ভুল অথবা আর বৈধ নয়।"


class OtpExpired(ApiError):
    status_code = 400
    code = "otp_expired"
    default_message = "The code has expired. Ask for a new one."
    default_message_bn = "কোডের মেয়াদ শেষ। নতুন কোড চান।"


class OtpRateLimited(ApiError):
    status_code = 429
    code = "otp_rate_limited"
    default_message = "Too many codes were asked for. Wait a little and try again."
    default_message_bn = "অনেকবার কোড চাওয়া হয়েছে। একটু অপেক্ষা করে আবার চেষ্টা করুন।"


class OtpCooldown(OtpRateLimited):
    code = "otp_cooldown"
    default_message = "A code was sent a moment ago. Wait before asking again."
    default_message_bn = "একটু আগে কোড পাঠানো হয়েছে। আবার চাইতে অপেক্ষা করুন।"


class OtpUnreachable(ApiError):
    """The person has no e-mail address or mobile number to send a code to, or the message could not be handed over."""

    status_code = 422
    code = "otp_no_target"
    default_message = "No e-mail address or mobile number is on file to send the code to. Ask an administrator."
    default_message_bn = "কোড পাঠানোর মতো ইমেইল বা মোবাইল নম্বর নেই। প্রশাসকের সাহায্য নিন।"


def answer(request: Request, error: ApiError) -> Response:
    """The error envelope as a normal response (no rollback). Use it where a counter has just been written."""
    from rest_framework.response import Response

    from core.common.api.exceptions import _build, _request_language

    status, body, headers = _build(error, _request_language(request))
    return Response(body, status=status, headers=headers)


def with_details(error: ApiError, **details: Any) -> ApiError:
    error.details = [{"field": k, "code": k, "message": str(v)} for k, v in details.items()]
    return error
