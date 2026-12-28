"""One migrated database per set of migrations, copied for each test worker.

Migrating from zero takes minutes of pure Python (Django rebuilds every model for every step), and each pytest worker
used to pay for it. The first worker now migrates a template, the others wait for it, and each copies it. The template's
name holds a hash of every migration file and of the locked packages, so a changed migration makes a new one.
`manage.py migrate_check` (part of `make ci`) still migrates from zero each time."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from django.conf import settings
from django.core.management import call_command
from django.db import connection, connections
from psycopg import sql

LOCK = 7_311_001  # an advisory lock number of our own
PREFIX = "template_br_"


def migrations_key(base: Path | None = None) -> str:
    base = base or Path(settings.BASE_DIR)
    digest = hashlib.sha256()
    for path in [*sorted(base.glob("**/migrations/*.py")), base / "uv.lock"]:
        digest.update(str(path.relative_to(base)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


@contextmanager
def _server() -> Iterator[psycopg.Connection]:
    db = connection.settings_dict
    with psycopg.connect(
        dbname="postgres", user=db["USER"], password=db["PASSWORD"], host=db["HOST"], port=db["PORT"] or 5432,
        autocommit=True,
    ) as server:  # fmt: skip
        yield server


def _exists(server: psycopg.Connection, name: str) -> bool:
    return server.execute("SELECT 1 FROM pg_database WHERE datname = %s", [name]).fetchone() is not None


def _migrate(name: str) -> None:
    original = connection.settings_dict["NAME"]
    connections["default"].close()
    connection.settings_dict["NAME"] = name
    try:
        call_command("migrate", interactive=False, verbosity=0)
    finally:
        connection.close()
        connection.settings_dict["NAME"] = original


def copy_migrated(target: str) -> None:
    """Make `target` a fresh copy of the migrated template, which is made first when there is none for these files."""
    template = PREFIX + migrations_key()
    with _server() as server:
        server.execute("SELECT pg_advisory_lock(%s)", [LOCK])  # gone with the connection
        if not _exists(server, template):
            half = f"{template}_half"  # renamed when complete, so a run that is stopped leaves no broken template
            server.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(half)))
            server.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(half)))
            _migrate(half)
            server.execute(
                sql.SQL("ALTER DATABASE {} RENAME TO {}").format(sql.Identifier(half), sql.Identifier(template))
            )
            older = server.execute(
                "SELECT datname FROM pg_database WHERE datname LIKE %s AND datname <> %s", [f"{PREFIX}%", template]
            ).fetchall()
            for (name,) in older:
                server.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        server.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(target)))
        server.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(sql.Identifier(target), sql.Identifier(template))
        )
