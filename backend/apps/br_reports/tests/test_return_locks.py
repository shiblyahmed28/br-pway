"""6.3: a locked month refuses a stock-in posted through the API; other offices cannot act on a return; the re-open is
answered through core's Approvals inbox."""

from __future__ import annotations

import pytest

from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import lock
from apps.br_reports.models import MonthlyReturn, ReturnStatus
from apps.br_reports.tests.test_monthly_return import BASE, make, today
from apps.br_store.tests.test_stock_in import IN, body, w  # noqa: F401  (fixture)
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db


def locked(w, org):  # noqa: F811
    ret = make(w)
    assert send(w.sk, "post", f"{BASE}{ret.pk}/check/").status_code == 200
    assert send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/submit/").status_code == 200
    assert (today().year, today().month) in lock.locked_months(w.store.office)
    return ret


def test_a_stock_in_posted_through_the_api_is_refused_in_a_locked_month(org, w):  # noqa: F811
    locked(w, org)
    refused = send(w.sk, "post", IN, body(w, header={"received_on": today().isoformat()}))
    assert refused.status_code == 400 and "month_locked" in str(refused.json())  # a back-dated receipt into the month
    earlier = send(w.sk, "post", IN, body(w, header={"received_on": f"{today().year - 1}-01-15"}))
    assert earlier.status_code == 400  # it would change the opening of the submitted month, and this one is closed


def test_a_stranger_cannot_submit_remind_reopen_or_answer_another_stores_return(org, w):  # noqa: F811
    ret = make(w)
    send(w.sk, "post", f"{BASE}{ret.pk}/check/")
    stranger = client_for(holder(org, "SSAE-LKM"), org)
    for action, data in (
        ("submit", None),
        ("remind", None),
        ("reopen", {"reason": "x"}),
        ("answer", {"action": "APPROVE"}),
    ):
        assert send(stranger, "post", f"{BASE}{ret.pk}/{action}/", data).status_code in (403, 404), action
    assert MonthlyReturn.objects.get(pk=ret.pk).status == ReturnStatus.CHECKED


def test_the_reopen_is_answered_in_the_approvals_inbox(org, w):  # noqa: F811
    ret = locked(w, org)
    send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/reopen/", {"reason": "A challan was missed."})
    den = client_for(w.den, org)
    inbox = send(den, "get", "/approvals/inbox/").json()
    rows = inbox["results"]
    row = next(r for r in rows if r["document_id"] == str(ret.pk))
    done = send(den, "post", f"/approvals/{row['id']}/act/", {"action": "APPROVE", "comment": "ok"})
    assert done.status_code == 200, done.json()
    assert MonthlyReturn.objects.get(pk=ret.pk).status == ReturnStatus.REOPENED
    assert lock.locked_months(w.store.office) == set()
