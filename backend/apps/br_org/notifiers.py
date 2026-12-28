"""Tells a person that a login is ready, or how to choose a new password. `LoginNotifier` is the interface; br_comms
sends the message (`settings.BR_LOGIN_NOTIFIER`)."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any

from django.conf import settings
from django.utils.module_loading import import_string

from core.accounts.models import User

logger = logging.getLogger(__name__)

FIRST_LOGIN = "/login/first"  # number, code, a password
FORGOTTEN = "/login/forgot"


class LoginNotifier(ABC):
    @abstractmethod
    def send(self, *, user: User, employee: Any, link: str) -> None:
        """Deliver `link` to the person (e-mail or SMS, by their channel preference). May raise; the caller keeps the
        account and reports that the link was not sent."""


class LoggingLoginNotifier(LoginNotifier):
    """For tests and a stack without messages: writes the page to the log."""

    def send(self, *, user: User, employee: Any, link: str) -> None:
        logger.info("login page for %s: %s", user.username, link)


def get_notifier() -> LoginNotifier:
    return import_string(settings.BR_LOGIN_NOTIFIER)()
