"""Events other BR code publishes on core's event bus become notifications here (the sender stays free of
notification code). Handlers must not raise (core/common/events.py)."""

from __future__ import annotations

from typing import Any

from .services import emit

# bus event -> (notification code, how to read the payload into a context)
BUS_EVENTS = {
    "br.otp.locked": lambda p: {"username": str(p.get("username", ""))},
    "br.email.cap_reached": lambda p: {"cap": p.get("cap", ""), "send_on": str(p.get("send_on", ""))},
    "br.sms.near_limit": lambda p: {"used": p.get("used", ""), "limit": p.get("limit", "")},
}


def connect(events: Any) -> None:
    for code, to_context in BUS_EVENTS.items():

        def handler(*, _code: str = code, _ctx: Any = to_context, **payload: Any) -> None:
            emit(_code, context=_ctx(payload))

        handler.__qualname__ = f"br_comms.notify[{code}]"
        events.subscribe(code, _cached(code, handler))


_handlers: dict[str, Any] = {}


def _cached(code: str, handler: Any) -> Any:
    """Subscribing twice (a test cleared the bus and `ready` ran again) must not stack two handlers."""
    return _handlers.setdefault(code, handler)
