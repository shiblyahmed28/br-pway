"""The notification catalogue: every event BR code can emit, who may be told, and what the wording may use.

Each BR app registers its events once at start-up (`register_event` in its `apps.py::ready()`); the events of the
modules not built yet are listed in `notify/events.py` so the matrix and the wording exist before the module does.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CHANNELS = ("IN_APP", "EMAIL", "SMS", "PUSH")
LANGS = ("bn", "en")
# Plain kinds, and the two that name a post (`OFFICE_POST:SSAE`).
PLAIN_KINDS = ("ACTOR", "SUBJECT", "REQUESTER", "APPROVER", "ADMIN")
POST_KINDS = ("OFFICE_POST", "SCOPE_POST")
_KIND = re.compile(
    r"^(?:(?:ACTOR|SUBJECT|REQUESTER|APPROVER|ADMIN)|(?:OFFICE_POST|SCOPE_POST):[A-Z0-9][A-Z0-9_-]{0,19})$"
)


def is_valid_kind(kind: str) -> bool:
    return bool(_KIND.match(kind))


@dataclass(frozen=True)
class EventDef:
    code: str
    module: str
    name_bn: str
    name_en: str
    recipient_kinds: tuple[str, ...]  # the rows the matrix shows for this event
    variables: tuple[str, ...] = field(default=())  # names the wording may use besides the common ones
    admin_copy: bool = False  # also goes to BR_ADMIN_COPY_EMAIL (by e-mail) when that is set
    link: str = ""  # path in the web app that the in-app message opens


COMMON_VARIABLES = ("office_name", "office_key", "actor_name", "ref", "link")

_events: dict[str, EventDef] = {}


def register_event(
    code: str,
    module: str,
    name_bn: str,
    name_en: str,
    recipient_kinds: tuple[str, ...] | list[str],
    *,
    variables: tuple[str, ...] = (),
    admin_copy: bool = False,
    link: str = "",
) -> EventDef:
    """Declare an event. Registering the same event again with the same meaning is fine (apps may be loaded twice)."""
    bad = [kind for kind in recipient_kinds if not is_valid_kind(kind)]
    if bad:
        raise ValueError(f"{code}: unknown recipient kind {bad}")
    definition = EventDef(code, module, name_bn, name_en, tuple(recipient_kinds), tuple(variables), admin_copy, link)
    existing = _events.get(code)
    if existing is not None and existing != definition:
        raise ValueError(f"Event {code!r} is already registered differently")
    _events[code] = definition
    return definition


def get_event(code: str) -> EventDef | None:
    return _events.get(code)


def all_events() -> list[EventDef]:
    return sorted(_events.values(), key=lambda e: (e.module, e.code))


def unregister_event(code: str) -> None:
    """Test helper."""
    _events.pop(code, None)
