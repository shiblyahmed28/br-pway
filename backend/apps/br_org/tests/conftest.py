"""Shared fixtures. Seeding the whole organogram with its roles takes seconds, so a module seeds it once, inside an
outer transaction that is rolled back when the module ends. Each test (marked `django_db`) runs in a savepoint inside
that transaction, so whatever it changes is undone before the next test."""

from __future__ import annotations

from collections.abc import Iterator
from io import StringIO

import pytest
from django.core.management import call_command
from django.db import transaction
from django.test.utils import override_settings

from apps.br_org import services


@pytest.fixture(scope="module")
def seeded_output(django_db_setup, django_db_blocker) -> Iterator[str]:
    """The text `seed_br_demo` printed when it built the demo organogram (HQ down to the 49 stores, with roles)."""
    with django_db_blocker.unblock():
        outer = transaction.atomic()
        outer.__enter__()
        try:
            out = StringIO()
            with override_settings(BR_DEMO_MODE=True):
                call_command("seed_br_demo", stdout=out)
            yield out.getvalue()
        finally:
            transaction.set_rollback(True)
            outer.__exit__(None, None, None)


@pytest.fixture
def org(seeded_output):
    """The BR organization with the seeded organogram, as `make seed-br` leaves it."""
    return services.br_organization()
