"""Wording: default files under `templates/notify/<code>.<channel>.<lang>.txt`, the Admin's own rows over them.

File format: for EMAIL the first line is `Subject: …`, then a blank line, then the body. Other channels are body only
(IN_APP may also start with `Subject:` for a title). PUSH has its own short texts (`push_text.py`). Wording is a
sandboxed Django template (core's
`notifications.sandbox`): `{{ office_name }}`, `{% if qty %}…{% endif %}`; no includes, no `load`."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from core.notifications import sandbox

from ..models import NotifyTemplate
from . import push_text
from .catalogue import COMMON_VARIABLES, EventDef

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates" / "notify"
_SUBJECT = "Subject:"


@dataclass(frozen=True)
class Wording:
    subject: str
    body: str
    custom: bool  # True: the Admin's own row; False: the default file


@lru_cache(maxsize=512)
def _default_text(code: str, channel: str, lang: str) -> str | None:
    path = TEMPLATE_DIR / f"{code}.{channel}.{lang}.txt"
    return path.read_text(encoding="utf-8") if path.is_file() else None


def split_subject(text: str) -> tuple[str, str]:
    first, _, rest = text.partition("\n")
    if first.startswith(_SUBJECT):
        return first[len(_SUBJECT) :].strip(), rest.lstrip("\n")
    return "", text


def default_wording(code: str, channel: str, lang: str) -> Wording | None:
    if channel == "PUSH":
        return Wording(*push_text.default_text(code, lang), False)
    text = _default_text(code, channel, lang)
    if text is None:
        return None
    subject, body = split_subject(text.rstrip("\n"))
    return Wording(subject, body, False)


def wording(code: str, channel: str, lang: str) -> Wording | None:
    """The Admin's row if there is one, else the default file; None when neither exists."""
    row = NotifyTemplate.objects.filter(event_code=code, channel=channel, lang=lang).first()
    if row is not None:
        return Wording(row.subject, row.body, True)
    return default_wording(code, channel, lang)


def check(source: str) -> str | None:
    """None when `source` is acceptable wording, else the reason (sandbox syntax error)."""
    return sandbox.check(source)


def names_a_value(source: str) -> bool:
    """A push may not carry values: it shows on a locked phone."""
    return "{{" in source or "{%" in source


def sample_context(event: EventDef) -> dict[str, Any]:
    """Made-up values for the preview and for the completeness check."""
    values: dict[str, Any] = {name: f"<{name}>" for name in (*COMMON_VARIABLES, *event.variables)}
    values.update(office_name="SSAE/WAY-Cumilla", office_key="SSAE/WAY-CML", actor_name="Shahana Parvin", ref="000123")
    return values


def render(text: Wording, data: dict[str, Any]) -> tuple[str, str]:
    """(subject, body). Autoescaping is off: the body is plain text (the e-mail HTML is built by escaping it)."""
    safe: dict[str, object] = {
        key: value for key, value in data.items() if isinstance(value, (str, int, float, bool, type(None)))
    }
    subject = sandbox.render(text.subject, safe) if text.subject else ""
    body = sandbox.render(text.body, safe)
    return _unescape(subject), _unescape(body)


def _unescape(text: str) -> str:
    # The sandbox escapes for HTML; messages are plain text, so undo it (the e-mail html is escaped again on build).
    return (
        text.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#x27;", "'")
        .replace("&amp;", "&")
    )
