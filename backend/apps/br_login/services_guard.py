"""Who may still try: five wrong passwords or codes lock a number for 15 minutes; limits per number and per network
address stop misuse (docs/WORKFLOW.md, "Login rules").

A try is counted before the password or code is compared and given back when it was right. So many requests sent at
the same moment cannot try more than five times.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from apps.br_org import services as org_services
from core.settings_registry import selectors as settings_selectors

from .errors import LoginLocked, TooMany, TooSoon, seconds
from .models import LoginGuard

MAX_WRONG = 5
LOCK = timedelta(minutes=15)
WINDOW_SECONDS = 600
CODE_WAIT_SECONDS = 60


def digest(value: str) -> str:
    """The only form in which numbers, codes and tokens are kept."""
    return hmac.new(settings.SECRET_KEY.encode(), f"br_login:{value}".encode(), hashlib.sha256).hexdigest()


def rule(key: str) -> int:
    return int(settings_selectors.get(key, org=org_services.br_organization()))


def _locked(row: LoginGuard) -> LoginLocked | None:
    now = timezone.now()
    if row.locked_until is None or row.locked_until <= now:
        return None
    error = LoginLocked()
    seconds(error, int((row.locked_until - now).total_seconds()) + 1)
    return error


def take(key: str) -> LoginGuard:
    """Count one try. Raises `LoginLocked` while the number is locked."""
    now = timezone.now()
    with transaction.atomic():
        LoginGuard.objects.get_or_create(key=key)
        row = LoginGuard.objects.select_for_update().get(key=key)
        error = _locked(row)
        if error is None:
            if row.locked_until is not None or (row.last_try_at and now - row.last_try_at > LOCK):
                row.failures, row.locked_until = 0, None  # the lock is over, or the last mistake is long ago
            row.failures += 1
            row.last_try_at = now
            if row.failures >= MAX_WRONG:
                row.locked_until = now + LOCK
            row.save(update_fields=["failures", "last_try_at", "locked_until"])
    if error is not None:
        raise error
    return row


def give_back(key: str) -> None:
    """The try was right. Earlier mistakes stay counted until the whole login succeeds."""
    with transaction.atomic():
        row = LoginGuard.objects.select_for_update().filter(key=key).first()
        if row is None:
            return
        row.failures = max(0, row.failures - 1)
        if row.failures < MAX_WRONG:
            row.locked_until = None
        row.save(update_fields=["failures", "locked_until"])


def clear(key: str) -> None:
    LoginGuard.objects.filter(key=key).update(failures=0, locked_until=None)


def _bump(key: str) -> int:
    cache.add(key, 0, WINDOW_SECONDS)
    try:
        return int(cache.incr(key))
    except ValueError:  # the counter ran out between the two calls
        cache.set(key, 1, WINDOW_SECONDS)
        return 1


def limit_address(ip: str | None) -> None:
    """Password tries and code requests of one network address in ten minutes."""
    if ip and _bump(f"br-login:ip:{ip}") > rule("br.login.tries_per_address"):
        raise TooMany()


def code_wait(key: str) -> int:
    """Seconds until this number may get a new code; 0: now, and the wait starts."""
    name = f"br-login:wait:{key}"
    now = timezone.now().timestamp()
    if cache.add(name, now + CODE_WAIT_SECONDS, CODE_WAIT_SECONDS):
        return 0
    return max(1, int((cache.get(name) or now + 1) - now))


def no_code_wait(key: str) -> None:
    """The message could not be sent: the person may try another way at once."""
    cache.delete(f"br-login:wait:{key}")


def limit_codes(key: str) -> None:
    if _bump(f"br-login:codes:{key}") > rule("br.login.codes_per_number"):
        raise TooMany()


def too_soon(left: int) -> TooSoon:
    error = TooSoon()
    seconds(error, left)
    return error
