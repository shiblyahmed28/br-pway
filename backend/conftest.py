"""Project-wide pytest plugins: fake JWKS, token and authenticated-client fixtures for every test."""

import pytest

from core.common import events, testing_db

pytest_plugins = ["core.accounts.tests.fixtures", "core.organizations.tests.fixtures"]


@pytest.fixture(autouse=True)
def _keep_event_subscribers():
    """The apps subscribe once, when Django starts: a test that clears or adds subscribers must not leave the next one
    in the same worker without them."""
    kept = {name: list(handlers) for name, handlers in events._subscribers.items()}
    yield
    events._subscribers.clear()
    events._subscribers.update(kept)


@pytest.fixture(scope="session")
def django_db_createdb(request):
    """Never from zero: the worker's database is a copy of the migrated template (core.common.testing_db)."""
    return False


@pytest.fixture(scope="session")
def django_db_keepdb(request):
    return True  # Django finds the copy made below and only checks that nothing is left to migrate


@pytest.fixture(scope="session")
def django_db_modify_db_settings(request, django_db_modify_db_settings_parallel_suffix, django_db_blocker):
    if request.config.getvalue("reuse_db") and not request.config.getvalue("create_db"):
        return  # the test database of the last run, as asked
    from django.db import connection

    with django_db_blocker.unblock():
        testing_db.copy_migrated(connection.creation._get_test_db_name())  # type: ignore[attr-defined]


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """The permission table is filled once for each worker, as `sync_permissions` leaves it in an installation.
    Else the first role of every test would write all of it again."""
    from core.rbac.services import sync_permissions

    with django_db_blocker.unblock():
        sync_permissions()
