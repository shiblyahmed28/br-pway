"""The door for stock (BUG-203). A BR store changes its stock only through the BR services, so that a stock out always
has its code and challan. The older document, transfer, reservation and requisition endpoints call the same services;
here they are refused for such a store, whoever calls and whatever right they hold.

The services ask `check()` before they write. Which route the caller came by is known from the request
(`StockDoorMiddleware`); a route is closed unless it is named in `OPEN_ROUTES`, so a new one starts closed. Work outside
a request (jobs, commands, seeders) is internal and passes, except a job that does what a closed endpoint was asked for:
it runs under `from_outside()` (BUG-218)."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from core.common.exceptions import PermissionDeniedError

# The BR endpoints, and the answers to approvals: the engine hands those to the BR service that owns the paper.
OPEN_ROUTES = ("api/v1/br/", "api/v1/approvals/")

route_var: ContextVar[str | None] = ContextVar("stock_route", default=None)

type Closed = Callable[[set[uuid.UUID]], bool]
_closed: list[Closed] = []


def close_for(closed: Closed) -> None:
    """`closed(warehouse_ids)`: is one of these stores kept by another module?"""
    if closed not in _closed:
        _closed.append(closed)


def is_open(route: str | None) -> bool:
    return route is None or route.startswith(OPEN_ROUTES)


@contextmanager
def from_outside() -> Iterator[None]:
    """The work inside is as closed as a route that is not named in `OPEN_ROUTES`."""
    token = route_var.set("")
    try:
        yield
    finally:
        route_var.reset(token)


def check(warehouse_ids: Iterable[uuid.UUID | None]) -> None:
    if is_open(route_var.get()):
        return
    wanted = {pk for pk in warehouse_ids if pk is not None}
    if wanted and any(closed(wanted) for closed in _closed):
        raise PermissionDeniedError(
            "The stock of this store is changed only through the stock pages of BR.",
            message_bn="এই স্টোরের মজুদ শুধু বিআর-এর স্টক পাতাগুলো দিয়ে বদলানো যায়।",
            code="br_store_only",
        )
