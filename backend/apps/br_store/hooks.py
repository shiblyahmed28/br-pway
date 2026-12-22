"""Hooks other BR modules plug into. `br_purchase` (5.3) registers `on_receipt` to move the lines of a purchase
requisition forward when stock arrives against it. Until then nothing is registered and a receipt is just posted."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

ReceiptHook = Callable[[Any, list[dict[str, Any]]], None]  # (receipt info, [{item, pool, grade, qty, rate}])

_receipt_hooks: list[ReceiptHook] = []


def register_receipt_hook(hook: ReceiptHook) -> None:
    if hook not in _receipt_hooks:
        _receipt_hooks.append(hook)


def on_receipt(info: Any, lines: list[dict[str, Any]]) -> None:
    """Called inside the posting transaction of an AGAINST_PR receipt."""
    for hook in list(_receipt_hooks):
        hook(info, lines)
