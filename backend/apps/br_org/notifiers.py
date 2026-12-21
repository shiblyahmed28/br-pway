"""Set-password links (1.4). `SetPasswordNotifier` is the interface; the stand-in below only logs the link. Prompt 2.2
puts the OTP service of br_comms behind the same interface (`settings.BR_SET_PASSWORD_NOTIFIER`)."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any

from django.conf import settings
from django.core import signing
from django.utils.module_loading import import_string

from core.accounts.models import User

logger = logging.getLogger(__name__)

SALT = "br.set-password"
MAX_AGE_SECONDS = 24 * 3600  # a link is valid for 24 hours (docs/modules/br_org.md rule 7)


class SetPasswordNotifier(ABC):
    @abstractmethod
    def send(self, *, user: User, employee: Any, link: str) -> None:
        """Deliver `link` to the person (e-mail or SMS, by their channel preference). May raise; the caller keeps the
        account and reports that the link was not sent."""


class LoggingSetPasswordNotifier(SetPasswordNotifier):
    """Stand-in until 2.2: writes the link to the log, so a developer can copy it. Never use it for real people."""

    def send(self, *, user: User, employee: Any, link: str) -> None:
        logger.info("set-password link for %s: %s", user.username, link)


def get_notifier() -> SetPasswordNotifier:
    return import_string(settings.BR_SET_PASSWORD_NOTIFIER)()  # type: ignore[no-any-return]


def make_link(user: User) -> str:
    """A signed, expiring path for the person to choose a password. The page that takes it comes with 2.2."""
    return f"/br/set-password/{signing.dumps({'u': str(user.pk)}, salt=SALT)}"


def read_token(token: str) -> str | None:
    """The user id a link names, or None when it is forged or older than 24 hours."""
    try:
        data = signing.loads(token, salt=SALT, max_age=MAX_AGE_SECONDS)
    except signing.BadSignature:
        return None
    return str(data.get("u")) or None
