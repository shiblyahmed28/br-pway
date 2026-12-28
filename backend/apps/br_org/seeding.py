"""The BR demo seed framework (0.4).

Each app may add a `seeds.py` with steps::

    from apps.br_org.seeding import SeedContext, br_seed

    @br_seed(order=20, name="offices")
    def seed_offices(ctx: SeedContext) -> None:
        office = ctx.get_or_create(Office, code="CML", defaults={"name_en": "Cumilla"})

Rules for a step: **idempotent** (use `ctx.get_or_create`, which looks the row up first and only records rows it
created), **never touches data it did not create**, and posts stock only through core's posting service. `order` runs
lower first (identity, then masters, then stock). `python manage.py seed_br_demo --reset` deletes only the rows
recorded in `SeedRecord`.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import dataclass, field
from typing import Any

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import models, transaction
from django.db.models.deletion import ProtectedError, RestrictedError
from django.utils.module_loading import autodiscover_modules

from .models import SEED_TAG, SeedRecord


class SeedError(Exception):
    pass


@dataclass(frozen=True)
class SeedStep:
    name: str
    order: int
    func: Callable[[SeedContext], None]
    own_transactions: bool = False


_steps: dict[str, SeedStep] = {}


def br_seed(
    *, order: int, name: str, own_transactions: bool = False
) -> Callable[[Callable[[SeedContext], None]], Callable[[SeedContext], None]]:
    """Register a seed step. The same name twice is a programming error. A step runs in one transaction, unless it says
    `own_transactions` (it commits as it goes, for work spread over several processes)."""

    def register(func: Callable[[SeedContext], None]) -> Callable[[SeedContext], None]:
        existing = _steps.get(name)
        if existing is not None and existing.func is not func:
            raise ValueError(f"BR seed step {name!r} is already registered")
        _steps[name] = SeedStep(name, order, func, own_transactions)
        return func

    return register


def unregister(*names: str) -> None:
    """Test helper."""
    for name in names:
        _steps.pop(name, None)


def steps() -> list[SeedStep]:
    """Every step, in run order. Imports each app's `seeds` module first."""
    autodiscover_modules("seeds")
    return sorted(_steps.values(), key=lambda s: (s.order, s.name))


@dataclass
class StepResult:
    name: str
    created: int = 0
    existing: int = 0
    seconds: float = 0


@dataclass
class SeedContext:
    step: str
    result: StepResult = field(init=False)

    def __post_init__(self) -> None:
        self.result = StepResult(self.step)

    def get_or_create(
        self, model: type[models.Model], defaults: dict[str, Any] | None = None, **lookup: Any
    ) -> tuple[Any, bool]:
        """Like Django's, but a row it creates is recorded for `--reset`; a row that already exists is left as it is."""
        obj = model._base_manager.filter(**lookup).first()
        if obj is not None:
            self.result.existing += 1
            return obj, False
        obj = model(**lookup, **(defaults or {}))
        obj.save()
        self.record(obj)
        self.result.created += 1
        return obj, True

    def record(self, obj: models.Model) -> None:
        """Mark an object the step created itself (for example through a service call) as demo data."""
        SeedRecord.objects.get_or_create(
            content_type=ContentType.objects.get_for_model(obj, for_concrete_model=False),
            object_id=str(obj.pk),
            defaults={"step": self.step, "seed_tag": SEED_TAG},
        )


def run(only: str | None = None) -> list[StepResult]:
    """Run the steps in order, each in its own transaction. `only` runs a single step by name."""
    selected = steps()
    if only is not None:
        selected = [s for s in selected if s.name == only]
        if not selected:
            raise SeedError(f"No seed step named {only!r}. Known: {', '.join(s.name for s in steps()) or 'none'}")
    results = []
    for step in selected:
        ctx = SeedContext(step.name)
        started = time.monotonic()
        with nullcontext() if step.own_transactions else transaction.atomic():
            step.func(ctx)
        ctx.result.seconds = time.monotonic() - started
        results.append(ctx.result)
    return results


def require_demo_mode(what: str = "reset") -> None:
    if not getattr(settings, "BR_DEMO_MODE", False):
        raise SeedError(
            f"Refusing to {what}: BR_DEMO_MODE is false. The demo data, --reset and --fresh are for demo and local "
            "installs only."
        )


def reset(only: str | None = None) -> dict[str, int]:
    """Delete the rows the seed created (newest first, so children go before parents) and nothing else. Refuses when
    BR_DEMO_MODE is false. Returns {step: rows deleted}. Rows that other data still points at are kept and counted
    under the key "kept"."""
    require_demo_mode()
    records = SeedRecord.objects.filter(seed_tag=SEED_TAG)
    if only is not None:
        records = records.filter(step=only)
    deleted: dict[str, int] = {}
    kept = 0
    with transaction.atomic():
        for record in records.order_by("-id").select_related("content_type"):
            model = record.content_type.model_class()
            if model is not None:
                try:
                    with transaction.atomic():
                        model._base_manager.filter(pk=record.object_id).delete()
                except (ProtectedError, RestrictedError):
                    kept += 1
                    continue
            deleted[record.step] = deleted.get(record.step, 0) + 1
            record.delete()
    if kept:
        deleted["kept"] = kept
    return deleted
