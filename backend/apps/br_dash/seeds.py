"""The demo story of 10.1 (`demo_story`), told by several processes at once: one store is one task."""

from __future__ import annotations

import multiprocessing
import os
from collections.abc import Sequence
from typing import Any

from django.conf import settings
from django.db import connection, connections

from apps.br_org import services as org_services
from apps.br_org.seeding import SeedContext, br_seed, require_demo_mode
from apps.inventory.services.defaults import ensure_defaults

from . import demo_story, selectors

_story: demo_story.Story | None = None


def _hurry() -> None:
    """Not waiting for the disk at every commit saves a good part of the time; after a crash one seeds again."""
    with connection.cursor() as cursor:
        cursor.execute("SET synchronous_commit = off")


def _tell(position: int) -> int:
    assert _story is not None
    _hurry()
    return _story.tell(demo_story.stores(_story.organization)[position])


def _snapshots(position: int) -> int:
    assert _story is not None
    _story.snapshots(demo_story.stores(_story.organization)[position])
    return 0


def _each(task: Any, positions: Sequence[int]) -> int:
    """Run the task for every store. A forked process must not share its parent's database connection."""
    workers = settings.BR_SEED_WORKERS or min(8, os.cpu_count() or 1)
    if workers == 1 or connection.in_atomic_block:  # inside a transaction (a test) nobody else would see the rows
        return sum(task(p) for p in positions)
    connections.close_all()
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        return sum(pool.imap_unordered(task, positions))


@br_seed(order=90, name="history", own_transactions=True)
def seed_history(ctx: SeedContext) -> None:
    """Three months of stock movements, papers and returns. Only into an empty ledger (`--fresh` empties it)."""
    global _story
    if not settings.BR_SEED_HISTORY:
        return
    organization = org_services.br_organization()
    if demo_story.already_told(organization):
        ctx.result.existing += 1
        return
    require_demo_mode("write invented stock movements")  # they could never be removed again (audit 10.1)
    _story = demo_story.Story()
    if not _story.items:
        return  # the item list is not seeded (the tests seed the organogram only)
    ensure_defaults(organization)  # the stock statuses, when core's own seed has not run
    demo_story.sanction(_story)
    every = range(len(demo_story.stores(organization)))
    ctx.result.created += _each(_tell, every)
    _story.scenes()
    _each(_snapshots, every)
    selectors.bump(organization.pk)
