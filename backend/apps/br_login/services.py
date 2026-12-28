"""The login itself (docs/WORKFLOW.md, "Login rules"; docs/modules/login.md).

Website: number and password, then a code. First login and forgotten password: number, code, new password. Phone app:
number and code. A ticket keeps the steps together; it opens nothing by itself.
An unknown number, a person who is switched off and a person without a password get the same answers as everybody
else, and the code of such a request is sent by a background job, so the time tells nothing either.
"""

from __future__ import annotations

import hmac
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.br_comms import otp
from apps.br_comms.errors import OtpUnreachable
from apps.br_comms.models import OtpPurpose
from apps.br_comms.notify.services import emit
from apps.br_org.models import Employee
from apps.br_org.phone import normalise_mobile
from core.accounts.models import User
from core.audit.context import ClientInfo
from core.audit.services import login_events
from core.common.exceptions import ValidationFailed

from . import services_guard as guard
from . import services_password as passwords
from . import services_session as sessions
from .errors import CodeExpired, CodeInvalid, LoginInvalid, LoginLocked, TicketInvalid
from .models import Flow, LoginAccount, LoginGuard, LoginSession, LoginTicket, RefreshToken, SessionEnd, Step

logger = logging.getLogger(__name__)

TICKET = timedelta(minutes=10)
CODE = timedelta(minutes=5)
PURPOSE = {
    Flow.LOGIN: OtpPurpose.LOGIN,
    Flow.FIRST_LOGIN: OtpPurpose.SET_PASSWORD,
    Flow.RESET: OtpPurpose.SET_PASSWORD,
    Flow.APP: OtpPurpose.MOBILE_SIGNIN,
}
CHANGED_EVENT = "br.login.password_changed"


@dataclass(frozen=True)
class Next:
    """What the page does next: `code`, `password` or `done`."""

    step: str
    ticket: str = ""
    masked_target: str = ""
    resend_after: int = 0
    sent: bool = True  # false: the message could not be sent, or one went out a moment ago
    can_remember: bool = False  # "Remember this computer" counts for this person
    session: LoginSession | None = None
    cookie: str = ""  # website session
    browser: str = ""  # "Remember this computer"
    tokens: sessions.AppTokens | None = None


# ---------------------------------------------------------------- people
def _number(raw: str) -> str:
    mobile = normalise_mobile(raw)
    if mobile is None:
        raise ValidationFailed(
            "Enter a mobile number like 01712345678.", message_bn="০১৭১২৩৪৫৬৭৮ এর মতো একটি মোবাইল নম্বর দিন।",
            details=[{"field": "mobile", "code": "invalid", "message": "Not a mobile number."}],
        )  # fmt: skip
    return mobile


def person_of(mobile: str) -> User | None:
    """The active person who signs in with this number (`+8801XXXXXXXXX`)."""
    employee = Employee.objects.filter(mobile=mobile, user__isnull=False).select_related("user").first()
    if employee is not None:
        user = employee.user if employee.is_active else None
    else:
        account = LoginAccount.objects.filter(mobile=mobile).select_related("user").first()
        user = account.user if account else None
    return user if user is not None and user.is_active else None


def _contacts(user: User) -> otp.Contacts:
    contacts = otp.contacts_of(user)
    if contacts.mobile:
        return contacts
    own = LoginAccount.objects.filter(user=user).values_list("mobile", flat=True).first()
    return otp.Contacts(email=contacts.email, mobile=own or "")


def number_of(user: User) -> str:
    return _contacts(user).mobile


# ---------------------------------------------------------------- codes
def _new_code() -> str:
    fixed = settings.OTP_FIXED_CODE
    if fixed and settings.DEBUG and settings.BR_DEMO_MODE:
        return str(fixed)
    return "".join(secrets.choice("0123456789") for _ in range(otp.CODE_LENGTH))


def send_code(ticket_id: Any, channel: str = "") -> bool:
    """Make the code of a ticket and send it. Without a person nothing is made. True when a message went out."""
    ticket = LoginTicket.objects.select_related("user").filter(pk=ticket_id, used_at__isnull=True).first()
    if ticket is None or ticket.user is None or ticket.step != Step.CODE:
        return False
    contacts = _contacts(ticket.user)
    try:
        channels = otp.resolve_channels(contacts, user=ticket.user, mode=channel or None)
    except OtpUnreachable:
        return False
    code = _new_code()
    LoginTicket.objects.filter(pk=ticket.pk).update(code_hash=guard.digest(f"{ticket.pk}:{code}"))
    language = otp.language_of(ticket.user)
    if otp.OtpService._deliver(PURPOSE[Flow(ticket.flow)], code, contacts, channels, language):
        return True
    LoginTicket.objects.filter(pk=ticket.pk).update(code_hash="")
    return False


def _target(user: User, channel: str = "") -> str:
    """Where the code of a person went, masked. Only for somebody who has shown the right password."""
    contacts = _contacts(user)
    try:
        return otp.masked_target(contacts, otp.resolve_channels(contacts, user=user, mode=channel or None))
    except OtpUnreachable:
        return ""


def _new_ticket(flow: str, step: str, user: User | None, key: str) -> tuple[LoginTicket, str]:
    token, now = secrets.token_urlsafe(32), timezone.now()
    ticket = LoginTicket.objects.create(
        id=uuid.uuid4(), token_hash=guard.digest(token), flow=flow, step=step, user=user, number_key=key,
        code_expires_at=now + CODE if step == Step.CODE else None, expires_at=now + TICKET,
    )  # fmt: skip
    return ticket, token


def _queue_code(ticket: LoginTicket, channel: str = "") -> None:
    from .tasks import send_code_task

    send_code_task.delay(str(ticket.pk), channel)


def _failed(user: User | None, key: str, client: ClientInfo, row: LoginGuard, what: str) -> LoginLocked | None:
    """Record a wrong password or code. Returns the lock when this was the fifth."""
    sessions.log(user, "failed", user or row, what=what)
    login_events.add("LOGIN_ERROR", user=user, client=client)
    error = guard._locked(row)
    if error is not None:
        sessions.log(user, "locked", user or row, minutes=int(guard.LOCK.total_seconds() // 60))
        logger.warning("login locked for 15 minutes", extra={"guard": str(row.pk)})
    return error


def _web(user: User, client: ClientInfo, *, browser: str = "") -> Next:
    session, cookie = sessions.start_web(user, client)
    login_events.add("LOGIN", user=user, client=client, session_id=str(session.pk))
    return Next("done", session=session, cookie=cookie, browser=browser)


# ---------------------------------------------------------------- website: number and password
def login(mobile: str, password: str, client: ClientInfo, *, browser: str = "") -> Next:
    """The password is checked first; only when it is right a code is sent (or, in a remembered browser, none)."""
    number = _number(mobile)
    guard.limit_address(client.ip)
    key = guard.digest(number)
    row = guard.take(key)
    user = person_of(number)
    account = LoginAccount.objects.filter(user=user).first() if user else None
    if not passwords.matches(account, password) or user is None:
        raise _failed(user, key, client, row, "password") or LoginInvalid()
    guard.give_back(key)

    if sessions.is_remembered(user, browser):
        guard.clear(key)
        return _web(user, client)

    wait = guard.code_wait(key)
    if not wait:
        guard.limit_codes(key)
    ticket, token = _new_ticket(Flow.LOGIN, Step.CODE, user, key)
    sent = not wait and send_code(ticket.pk)
    if not wait and not sent:
        guard.no_code_wait(key)
    return Next(
        "code", ticket=token, masked_target=_target(user), sent=sent,
        resend_after=wait or (guard.CODE_WAIT_SECONDS if sent else 0),
        can_remember=sessions.remembers_browsers(user),
    )  # fmt: skip


# ---------------------------------------------------------------- number only: first login, forgotten password, phone
def start(flow: str, mobile: str, client: ClientInfo) -> Next:
    number = _number(mobile)
    guard.limit_address(client.ip)
    key = guard.digest(number)
    wait = guard.code_wait(key)
    if not wait:
        guard.limit_codes(key)
    ticket, token = _new_ticket(flow, Step.CODE, person_of(number), key)
    if not wait:
        _queue_code(ticket)
    return Next(
        "code", ticket=token, masked_target=otp.mask_mobile(number), sent=not wait,
        resend_after=wait or guard.CODE_WAIT_SECONDS,
    )  # fmt: skip


def _open_ticket(token: str, step: str, *, lock: bool = False) -> LoginTicket:
    rows = LoginTicket.objects.select_for_update() if lock else LoginTicket.objects.all()
    ticket = rows.filter(token_hash=guard.digest(token), step=step, used_at__isnull=True).first()
    if ticket is None or ticket.expires_at <= timezone.now():
        raise TicketInvalid()
    return ticket


def resend(token: str, client: ClientInfo, *, channel: str = "") -> Next:
    """A new code for the same login; the old one stops working. `channel` "email" is the way out when SMS is down."""
    ticket = _open_ticket(token, Step.CODE)
    guard.limit_address(client.ip)
    wait = guard.code_wait(ticket.number_key)
    if wait:
        raise guard.too_soon(wait)
    guard.limit_codes(ticket.number_key)
    LoginTicket.objects.filter(pk=ticket.pk).update(code_hash="", code_expires_at=timezone.now() + CODE)
    sent, target = True, ""
    if ticket.flow == Flow.LOGIN:  # the password was right: this person may know whether the message went out
        sent = send_code(ticket.pk, channel)
        target = _target(ticket.user, channel) if ticket.user else ""
        if not sent:
            guard.no_code_wait(ticket.number_key)
    else:
        _queue_code(ticket, channel)
    return Next(
        "code", ticket=token, masked_target=target, sent=sent, resend_after=guard.CODE_WAIT_SECONDS if sent else 0
    )


def confirm(
    token: str, code: str, client: ClientInfo, *, remember: bool = False, device_id: str = "", device_name: str = ""
) -> Next:
    ticket = _open_ticket(token, Step.CODE)
    if ticket.code_expires_at is None or ticket.code_expires_at <= timezone.now():
        raise CodeExpired()
    if ticket.flow == Flow.APP and not device_id:
        raise ValidationFailed(
            "The phone did not say which one it is.", message_bn="ফোনের পরিচয় পাওয়া যায়নি।",
            details=[{"field": "device_id", "code": "required", "message": "Required."}],
        )  # fmt: skip
    row = guard.take(ticket.number_key)
    with transaction.atomic():  # one use, also when two requests bring the right code at the same moment
        ticket = _open_ticket(token, Step.CODE, lock=True)
        user = ticket.user
        right = hmac.compare_digest(ticket.code_hash, guard.digest(f"{ticket.pk}:{code.strip()}"))
        if right and user is not None and user.is_active:
            LoginTicket.objects.filter(pk=ticket.pk).update(used_at=timezone.now(), code_hash="")
        else:
            right = False
    if not right or user is None:
        raise _failed(user, ticket.number_key, client, row, "code") or CodeInvalid()

    if ticket.flow in (Flow.FIRST_LOGIN, Flow.RESET):
        guard.give_back(ticket.number_key)
        _, following = _new_ticket(ticket.flow, Step.PASSWORD, user, ticket.number_key)
        return Next("password", ticket=following)
    guard.clear(ticket.number_key)
    if ticket.flow == Flow.APP:
        tokens = sessions.start_app(user, client, device_id, device_name)
        login_events.add("LOGIN", user=user, client=client, session_id=str(tokens.session.pk))
        return Next("done", session=tokens.session, tokens=tokens)
    browser = sessions.remember_browser(user) if remember and sessions.remembers_browsers(user) else ""
    return _web(user, client, browser=browser)


# ---------------------------------------------------------------- passwords
def _tell(user: User) -> None:
    emit(CHANGED_EVENT, actor=user, ref=("accounts.user", str(user.pk)), context={"subject_user_id": str(user.pk)})


def set_password(token: str, new_password: str, client: ClientInfo) -> Next:
    """The last step of the first login and of a forgotten password. Every other login of the person ends."""
    with transaction.atomic():
        ticket = _open_ticket(token, Step.PASSWORD, lock=True)
        user = ticket.user
        if user is None or not user.is_active:
            raise TicketInvalid()
        passwords.validate(user, new_password, number_of(user))  # refused: the ticket stays good for another try
        LoginTicket.objects.filter(pk=ticket.pk).update(used_at=timezone.now())
        had_one = passwords.store(user, new_password)
        sessions.end_all(user, SessionEnd.PASSWORD)
        sessions.log(user, "password_reset" if had_one else "password_set", user)
        if had_one:
            _tell(user)
    guard.clear(ticket.number_key)
    return _web(user, client)


def change_password(
    user: User, current: str, new_password: str, client: ClientInfo, *, keep: LoginSession | None = None
) -> None:
    """The signed-in person changes the password. Other logins end; the one they work in stays."""
    key = guard.digest(number_of(user) or f"user:{user.pk}")
    row = guard.take(key)
    if not passwords.matches(LoginAccount.objects.filter(user=user).first(), current):
        raise _failed(user, key, client, row, "password") or ValidationFailed(
            "The current password is wrong.", message_bn="বর্তমান পাসওয়ার্ড ভুল।",
            details=[{"field": "current_password", "code": "invalid", "message": "Wrong."}],
        )  # fmt: skip
    guard.give_back(key)
    passwords.validate(user, new_password, number_of(user))
    with transaction.atomic():
        passwords.store(user, new_password)
        sessions.end_all(user, SessionEnd.PASSWORD, keep=keep)
        sessions.log(user, "password_changed", user)
        _tell(user)


def set_password_by_command(user: User, password: str, mobile: str = "") -> None:
    """`manage.py set_login_password`: the first Admin has nobody who could send them a code."""
    with transaction.atomic():
        if mobile:
            number = _number(mobile)
            holder = person_of(number)
            if holder is not None and holder.pk != user.pk:
                raise ValidationFailed("Another person signs in with this number.")
            if not otp.contacts_of(user).mobile:
                account, _ = LoginAccount.objects.get_or_create(user=user)
                account.mobile = number
                account.save(update_fields=["mobile"])
            elif otp.contacts_of(user).mobile != number:
                raise ValidationFailed("The staff record of this person has another number. Change it there.")
        if not number_of(user):
            raise ValidationFailed("This person has no mobile number. Give one with --mobile.")
        passwords.validate(user, password, number_of(user))
        had_one = passwords.store(user, password)
        sessions.end_all(user, SessionEnd.PASSWORD)
        sessions.log(None, "password_reset" if had_one else "password_set", user, by="command")


# ---------------------------------------------------------------- signing out, clean-up
def logout(session: LoginSession, client: ClientInfo) -> None:
    if sessions.end(session, SessionEnd.LOGOUT):
        login_events.add("LOGOUT", user=session.user, client=client, session_id=str(session.pk))


def purge() -> int:
    """Rows nobody needs any more: tickets and counters of past days, refresh tokens of ended phones."""
    now = timezone.now()
    count = LoginTicket.objects.filter(expires_at__lt=now - timedelta(days=1)).delete()[0]
    count += LoginGuard.objects.filter(last_try_at__lt=now - timedelta(days=1)).delete()[0]
    count += RefreshToken.objects.filter(session__ended_at__lt=now - timedelta(days=7)).delete()[0]
    return count
