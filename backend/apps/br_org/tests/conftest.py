"""Shared fixtures. Seeding the whole organogram with its roles takes seconds, so a module seeds it once, inside an
outer transaction that is rolled back when the module ends. Each test (marked `django_db`) runs in a savepoint inside
that transaction, so whatever it changes is undone before the next test."""

from __future__ import annotations

import os
from collections.abc import Iterator
from io import StringIO
from unittest import mock

import pytest
from django.conf import settings
from django.core.management import call_command
from django.db import connection, transaction
from django.test.utils import override_settings

from apps.br_org import notifiers, services
from core.accounts.adapters.keycloak_admin import MockKeycloakAdmin
from core.accounts.models import User

_steady: set[str] = set()  # the test databases this worker has prepared


def _steady_statistics() -> None:
    """Tests roll their rows back, so autovacuum finds big tables with nothing in them and notes "0 rows". Postgres
    then plans nested loops over the seeded roles, and one DELETE took minutes. Keep autovacuum off the tables of the
    test database and clear a "0 rows" left by an earlier run. Speed only: no result depends on it (D-BR-081)."""
    name = str(connection.settings_dict["NAME"])
    if name in _steady or not name.startswith("test_") or connection.in_atomic_block:
        return
    with connection.cursor() as cur:
        cur.execute(
            "SELECT format('ALTER TABLE %I.%I SET (autovacuum_enabled = false)', n.nspname, c.relname)"
            " FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE c.relkind = 'r' AND n.nspname = 'public' AND c.reloptions IS NULL"
        )
        for (statement,) in cur.fetchall():
            cur.execute(statement)
        cur.execute("VACUUM")
    _steady.add(name)


@pytest.fixture(scope="module")
def seeded_output(django_db_setup, django_db_blocker) -> Iterator[str]:
    """The text `seed_br_demo` printed when it built the demo organogram (HQ down to the 49 stores, with roles)."""
    with django_db_blocker.unblock():
        _steady_statistics()
        MockKeycloakAdmin.clear()
        outer = transaction.atomic()
        outer.__enter__()
        try:
            User.objects.create(
                keycloak_sub="sub-seed-super", username="seed-super", is_super_admin=True
            )  # the seed acts as them
            out = StringIO()
            with (
                override_settings(
                    BR_DEMO_MODE=True, BR_SEED_ITEMS=False, ADAPTERS={**settings.ADAPTERS, "keycloak_admin": "mock"}
                ),
                mock.patch.dict(os.environ, {"SEED_DEMO_PASSWORD": "Demo@12345"}),
            ):
                call_command("seed_br_demo", stdout=out)
            yield out.getvalue()
        finally:
            transaction.set_rollback(True)
            outer.__exit__(None, None, None)
            MockKeycloakAdmin.clear()


@pytest.fixture
def org(seeded_output):
    """The BR organization with the seeded organogram, as `make seed-br` leaves it."""
    return services.br_organization()


@pytest.fixture(autouse=True)
def _mock_keycloak(settings, monkeypatch):
    """The dev stack points the Keycloak adapter at the real server; tests use the in-memory one. The demo seed needs
    a password (a test-only one)."""
    settings.ADAPTERS = {**settings.ADAPTERS, "keycloak_admin": "mock"}
    monkeypatch.setenv("SEED_DEMO_PASSWORD", "Demo@12345")


class Recorder(notifiers.SetPasswordNotifier):
    sent: list[tuple[str, str]] = []

    def send(self, *, user, employee, link):
        self.sent.append((user.username, link))


class Failing(notifiers.SetPasswordNotifier):
    def send(self, *, user, employee, link):
        raise RuntimeError("the gateway is down")


@pytest.fixture
def recorder(settings):
    Recorder.sent = []
    settings.BR_SET_PASSWORD_NOTIFIER = "apps.br_org.tests.conftest.Recorder"
    return Recorder


@pytest.fixture
def admin(org):
    """A signed-in super admin (the whole organization)."""
    from core.organizations.tests.factories import make_member
    from core.organizations.tests.fixtures import client_for

    user = User.objects.create(keycloak_sub="sub-sysadmin-hrm", username="sysadmin-hrm", is_super_admin=True)
    make_member(user, org)
    return client_for(user, org)
