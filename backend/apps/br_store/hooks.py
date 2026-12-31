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


ReceiptCheck = Callable[..., None]  # (office, PR number, prepared lines, reason): raise to refuse

_receipt_checks: list[ReceiptCheck] = []


def register_receipt_check(check: ReceiptCheck) -> None:
    if check not in _receipt_checks:
        _receipt_checks.append(check)


def check_receipt(office: Any, pr_ref: str, lines: list[Any], reason: str = "") -> None:
    """Called when an AGAINST_PR receipt is written: the purchase requisition module says whether it is open and the
    lines are on it, within what was approved."""
    for check in list(_receipt_checks):
        check(office, pr_ref, lines, reason)


UndoneHook = Callable[[Any, Any], None]  # (receipt info, actor)

_undone_hooks: list[UndoneHook] = []


def register_undone_hook(hook: UndoneHook) -> None:
    if hook not in _undone_hooks:
        _undone_hooks.append(hook)


def on_receipt_reversed(info: Any, actor: Any) -> None:
    """Called inside the reversal of an AGAINST_PR receipt, while its stage is still POSTED."""
    for hook in list(_undone_hooks):
        hook(info, actor)
