"""14.1: 50 papers at the same moment get 50 different numbers without holes. In its own module because it commits for
real (the database is emptied after it)."""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection, transaction

from apps.br_org.models import Office
from apps.br_store import services_memo
from apps.br_store.models import MemoCounter, MemoEntry, MemoKind
from apps.br_store.tests.test_direct_out_concurrency import org  # noqa: F401

pytestmark = pytest.mark.django_db(transaction=True)
PAPERS = 50
KINDS = services_memo.PAPER_KINDS


def test_fifty_papers_at_once_get_fifty_numbers_without_holes(org):  # noqa: F811
    office = Office.objects.get(organization=org, key="SSAE/WAY-CML")
    start = threading.Barrier(PAPERS + 10)

    def paper(n: int) -> str | None:
        """Every sixth paper fails after it took its number: that number must come back."""
        try:
            with transaction.atomic():
                connection.ensure_connection()
                start.wait(timeout=30)
                kind = MemoKind(KINDS[n % len(KINDS)])
                made = services_memo.give(office, kind, ("transfer", uuid.uuid4()), ("", ""), actor=None)
                if n % 6 == 5:
                    raise ValueError
                return made.number
        except ValueError:
            return None
        finally:
            connection.close()

    with ThreadPoolExecutor(PAPERS + 10) as pool:
        numbers = [x for x in pool.map(paper, range(PAPERS + 10)) if x]
    assert len(numbers) == len(set(numbers)) == PAPERS
    assert sorted(MemoEntry.objects.values_list("seq", flat=True)) == list(range(1, PAPERS + 1))
    assert MemoCounter.objects.get().last == PAPERS
