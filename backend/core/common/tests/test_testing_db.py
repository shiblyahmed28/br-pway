"""The migrated template the test workers copy (core.common.testing_db)."""

from __future__ import annotations

from pathlib import Path

import pytest
from django.db import connection

from core.common import testing_db


def _tree(base: Path) -> Path:
    folder = base / "app" / "migrations"
    folder.mkdir(parents=True)
    (folder / "0001_initial.py").write_text("one")
    (base / "uv.lock").write_text("django 1")
    return folder


def test_the_key_follows_the_migrations_and_the_packages(tmp_path):
    folder = _tree(tmp_path)
    first = testing_db.migrations_key(tmp_path)
    assert testing_db.migrations_key(tmp_path) == first
    (tmp_path / "app" / "models.py").write_text("no migration")
    assert testing_db.migrations_key(tmp_path) == first
    (folder / "0002_more.py").write_text("two")
    second = testing_db.migrations_key(tmp_path)
    (folder / "0002_more.py").write_text("two, changed")
    third = testing_db.migrations_key(tmp_path)
    (tmp_path / "uv.lock").write_text("django 2")
    assert len({first, second, third, testing_db.migrations_key(tmp_path)}) == 4


@pytest.mark.django_db
def test_this_database_is_a_copy_with_every_migration_applied():
    from django.db.migrations.executor import MigrationExecutor

    executor = MigrationExecutor(connection)
    assert executor.migration_plan(executor.loader.graph.leaf_nodes()) == []
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", [testing_db.PREFIX + testing_db.migrations_key()]
        )
        assert cursor.fetchone() is not None
