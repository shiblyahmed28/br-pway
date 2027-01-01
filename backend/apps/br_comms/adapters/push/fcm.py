"""Firebase Cloud Messaging, HTTP v1 (https://firebase.google.com/docs/cloud-messaging/send/v1-api).

The service account file (`FCM_SERVICE_ACCOUNT_FILE`) signs a short JWT; Google gives an access token of one hour for
it. The token stays in the memory of the process: never in Redis, the database or a log."""

from __future__ import annotations

import base64
import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from typing import Any, ClassVar

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.conf import settings

from .. import NotConfigured
from .base import PushAdapter, PushResult

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105  (an address, not a secret)
SEND_URL = "https://fcm.googleapis.com/v1/projects/{project}/messages:send"
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
TIMEOUT = 10  # seconds
DEAD = {"UNREGISTERED", "SENDER_ID_MISMATCH"}  # the app is gone, or the token is of another Firebase project


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # the signed request goes to the two fixed hosts only


_opener = urllib.request.build_opener(_NoRedirect)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _post(url: str, body: bytes, headers: Mapping[str, str]) -> tuple[int, dict[str, Any]]:
    """(HTTP status, answer). Network errors pass through."""
    request = urllib.request.Request(url, data=body, method="POST", headers=dict(headers))  # noqa: S310  (fixed hosts)
    try:
        with _opener.open(request, timeout=TIMEOUT) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    try:
        answer = json.loads(raw or b"{}")
    except ValueError:
        answer = {}
    return status, answer if isinstance(answer, dict) else {}


def error_code(answer: Mapping[str, Any]) -> str:
    """FCM's own code (`UNREGISTERED`, `QUOTA_EXCEEDED` …), else the general status of the answer."""
    error = answer.get("error")
    if not isinstance(error, dict):
        return ""
    for detail in error.get("details") or []:
        if isinstance(detail, dict):
            if detail.get("errorCode"):
                return str(detail["errorCode"])
            fields = [f.get("field") for f in detail.get("fieldViolations") or [] if isinstance(f, dict)]
            if "message.token" in fields:
                return "UNREGISTERED"  # not a token at all: nobody will ever be reached with it
    return str(error.get("status") or "")


class FcmPushAdapter(PushAdapter):
    name = "fcm"
    label = "Firebase (FCM)"
    _tokens: ClassVar[dict[str, tuple[str, float]]] = {}  # service account -> (access token, good until)
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self) -> None:
        self.account = self._read(str(getattr(settings, "FCM_SERVICE_ACCOUNT_FILE", "") or ""))

    @staticmethod
    def _read(path: str) -> dict[str, str]:
        try:
            with open(path, encoding="utf-8") as handle:
                found = json.load(handle)
        except (OSError, ValueError):
            return {}
        names = ("project_id", "client_email", "private_key")
        if not isinstance(found, dict) or not all(isinstance(found.get(x), str) and found[x] for x in names):
            return {}
        return {x: found[x] for x in names}

    def missing(self) -> list[str]:
        return [] if self.account else ["FCM_SERVICE_ACCOUNT_FILE"]

    def _assertion(self) -> str:
        now = int(time.time())
        head = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
        claims = {"iss": self.account["client_email"], "scope": SCOPE, "aud": TOKEN_URL, "iat": now, "exp": now + 3600}
        signed = f"{head}.{_b64(json.dumps(claims).encode())}"
        try:
            key = serialization.load_pem_private_key(self.account["private_key"].encode(), password=None)
        except (ValueError, TypeError):
            raise NotConfigured("The private key in FCM_SERVICE_ACCOUNT_FILE cannot be read.") from None
        if not isinstance(key, rsa.RSAPrivateKey):
            raise NotConfigured("The private key in FCM_SERVICE_ACCOUNT_FILE is not an RSA key.")
        return f"{signed}.{_b64(key.sign(signed.encode(), padding.PKCS1v15(), hashes.SHA256()))}"

    def _access(self, *, fresh: bool = False) -> str:
        account = self.account["client_email"]
        with self._lock:
            known = self._tokens.get(account)
            if known and not fresh and known[1] > time.time():
                return known[0]
            form = {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": self._assertion()}
            status, answer = _post(
                TOKEN_URL, urllib.parse.urlencode(form).encode(), {"Content-Type": "application/x-www-form-urlencoded"}
            )
            if 400 <= status < 500 and status != 429:
                raise NotConfigured("Google refused the service account of FCM_SERVICE_ACCOUNT_FILE.")
            token = answer.get("access_token")
            if status != 200 or not isinstance(token, str):
                raise OSError("no access token")
            self._tokens[account] = (token, time.time() + int(answer.get("expires_in") or 3600) - 300)
            return token

    def send(self, token: str, title: str, body: str, data: Mapping[str, str]) -> PushResult:
        if missing := self.missing():
            raise NotConfigured(
                f"PUSH_PROVIDER=fcm ({self.label}) is not configured: set {', '.join(missing)} in .env."
            )
        message = {
            "message": {
                "token": token, "notification": {"title": title, "body": body},
                "data": {k: str(v) for k, v in data.items()}, "android": {"priority": "HIGH"},
            }
        }  # fmt: skip
        url = SEND_URL.format(project=urllib.parse.quote(self.account["project_id"], safe=""))
        try:
            status, answer = self._send(url, message, self._access())
            if status == 401:  # the access token was withdrawn before its time
                status, answer = self._send(url, message, self._access(fresh=True))
        except OSError:  # no connection, or Google is down. A push that comes twice does no harm
            return self._failed("no_connection", retry=True)
        if status == 200:
            return PushResult("SENT", self.name, str(answer.get("name") or "").rpartition("/")[2])
        code = error_code(answer) or f"http_{status}"
        if code in DEAD:
            return PushResult("FAILED", self.name, error=code, retry=False, dead=True)
        return self._failed(code, retry=status == 429 or status >= 500)

    @staticmethod
    def _send(url: str, message: Mapping[str, Any], access: str) -> tuple[int, dict[str, Any]]:
        headers = {"Authorization": f"Bearer {access}", "Content-Type": "application/json; charset=utf-8"}
        return _post(url, json.dumps(message).encode(), headers)

    def _failed(self, code: str, *, retry: bool) -> PushResult:
        logger.warning("push not sent by %s: %s", self.label, code)  # never the token or the text
        return PushResult("FAILED", self.name, error=code, retry=retry)
