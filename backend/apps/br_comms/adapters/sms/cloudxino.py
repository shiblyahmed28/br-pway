"""CloudXino SMS (https://sms.cloudxino.com/docs), the gateway chosen for this project (D-BR-084)."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from ._real import KeyedSmsAdapter
from .base import NotConfigured, SmsResult, count_segments

logger = logging.getLogger(__name__)

BASE_URL = "https://sms.cloudxino.com/api/v1"
TIMEOUT = 10  # seconds
TRY_LATER = {"rate_limited", "daily_limit_exceeded", "insufficient_balance"}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # the key and secret go to the documented host only


_opener = urllib.request.build_opener(_NoRedirect)


class GatewayError(Exception):
    """The gateway answered with an error. `code` is its own error code, or `http_<status>`."""

    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status, self.code = status, code


def _error_code(status: int, raw: bytes) -> str:
    """The error code of an answer. The docs list the codes but not the body, so look where such a code can be."""
    try:
        body = json.loads(raw)
    except ValueError:
        return f"http_{status}"
    if not isinstance(body, dict):
        return f"http_{status}"
    error = body.get("error")
    found = body.get("code") or (error.get("code") if isinstance(error, dict) else error)
    return found[:60] if isinstance(found, str) and found.replace("_", "").isalnum() else f"http_{status}"


class CloudXinoSmsAdapter(KeyedSmsAdapter):
    name = "cloudxino"
    label = "CloudXino SMS"
    required = ("SMS_API_KEY", "SMS_API_SECRET")

    def call(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        """One API call. Raises `GatewayError` for an error answer; network errors pass through."""
        if missing := self.missing():
            raise NotConfigured(f"{self.label} is not configured: set {', '.join(missing)} in .env.")
        request = urllib.request.Request(  # noqa: S310  (a fixed https address)
            f"{BASE_URL}{path}", data=None if payload is None else json.dumps(payload).encode(), method=method,
            headers={
                "X-API-Key": self.config["SMS_API_KEY"], "X-API-Secret": self.config["SMS_API_SECRET"],
                "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "sms-client/1.0",
            },
        )  # fmt: skip
        try:
            with _opener.open(request, timeout=TIMEOUT) as response:
                body = json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as error:
            raise GatewayError(error.code, _error_code(error.code, error.read())) from None
        return body if isinstance(body, dict) else {"results": body}

    def deliver(self, to: str, text: str, sender: str) -> SmsResult:
        payload = {"to": [to.lstrip("+")], "message": text}
        try:
            try:
                body = self.call("POST", "/sms/send", {**payload, "from": sender} if sender else payload)
            except GatewayError as error:
                if not sender or error.code != "sender_id_not_allowed":
                    raise
                # refused before anything was sent: use the account's own default sender id
                logger.warning("sms sender id is not approved at %s: the default one is used", self.label)
                body = self.call("POST", "/sms/send", payload)
        except GatewayError as error:
            again = error.code in TRY_LATER or error.status == 429 or error.status >= 500
            return self._failed(error.code, retry=again)
        except urllib.error.URLError as error:
            # refused or no route: nothing was sent. A timeout may come after the gateway took the message.
            return self._failed("no_connection", retry=not isinstance(error.reason, TimeoutError))
        except (OSError, ValueError):
            return self._failed("no_answer", retry=False)  # it may have been taken: a retry could send it twice
        messages = body.get("messages") or []
        if not messages or messages[0].get("status") in ("failed", "rejected"):
            return self._failed("rejected", retry=False)
        parts = body.get("segments") or count_segments(text).parts
        return SmsResult("SENT", self.name, str(messages[0].get("id") or ""), int(parts))

    def _failed(self, code: str, *, retry: bool) -> SmsResult:
        logger.warning("sms not sent by %s: %s", self.label, code)  # never the number or the text
        return SmsResult("FAILED", self.name, error=code, retry=retry)
