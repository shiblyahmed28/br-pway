"""6.3: the monthly return workflow (draft, reminder, check, submit and lock, mail, due-date flag, re-open)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal as D

import pytest
from django.utils import timezone

from apps.br_comms.models import Delivery
from apps.br_org.models import Office
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import lock, services
from apps.br_reports.bre1730 import DHAKA
from apps.br_reports.models import MonthlyReturn, ReturnStatus
from apps.br_store.models import MemoEntry
from apps.br_store.tests.test_direct_out import w  # noqa: F401  (fixture)
from core.common.exceptions import ValidationFailed
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db
BASE = "/monthly-returns/"


def today():
    return timezone.now().astimezone(DHAKA).date()


def make(w, *, year=None, month=None, due=None, status=ReturnStatus.DRAFT):  # noqa: F811
    t = today()
    return MonthlyReturn.objects.create(
        organization=w.org, office=w.store.office, year=year or t.year, month=month or t.month,
        due_on=due or t + timedelta(days=10), drafted_at=timezone.now(), status=status,
    )  # fmt: skip


def with_mail(*users):
    """The people of the chain have an address (a person with none is skipped, and is not listed as mailed)."""
    for user in users:
        type(user).objects.filter(pk=user.pk).update(email=f"{user.username}@example.test")


def run(w):  # noqa: F811
    """A return of the current month that the Store Keeper checked."""
    ret = make(w)
    assert send(w.sk, "post", f"{BASE}{ret.pk}/check/").status_code == 200
    return ret


def sent(code):
    mails = Delivery.objects.filter(event_code=code, channel="EMAIL", recipient__isnull=False)
    return {found(d.recipient).username for d in mails}


@pytest.mark.setting("br.return.draft_day")
def test_the_draft_is_made_for_last_month_on_the_draft_day_and_only_once(org, w):  # noqa: F811
    w.set("br.return.draft_day", 3)
    assert services.draft_all(date(2026, 12, 2)) == 0
    first = services.draft_all(date(2026, 12, 3))
    assert first >= 1 and services.draft_all(date(2026, 12, 4)) == 0
    ret = MonthlyReturn.objects.get(office=w.store.office)
    assert (ret.year, ret.month, ret.status) == (2026, 11, ReturnStatus.DRAFT) and ret.due_on == date(2026, 12, 20)
    assert services.draft_all(date(2027, 1, 5)) >= 1  # January drafts December
    assert MonthlyReturn.objects.filter(office=w.store.office, year=2026, month=12).exists()


def test_the_reminder_goes_once_a_day_inside_the_window(org, w):  # noqa: F811
    ret = make(w, due=date(2026, 12, 20))
    assert services.remind_all(date(2026, 12, 10)) == 0  # 10 days left, window is 5
    assert services.remind_all(date(2026, 12, 15)) == 1 and services.remind_all(date(2026, 12, 15)) == 0
    assert services.remind_all(date(2026, 12, 16)) == 1
    assert Delivery.objects.filter(event_code="br.return.reminder", ref_id=str(ret.pk)).exists()


def test_the_keeper_checks_the_in_charge_submits_and_the_month_locks(org, w):  # noqa: F811
    ret = make(w)
    ssae = client_for(w.incharge, org)
    assert send(ssae, "post", f"{BASE}{ret.pk}/submit/").status_code == 409  # not checked yet
    assert send(ssae, "post", f"{BASE}{ret.pk}/check/").status_code == 403  # the keeper checks
    assert send(w.sk, "post", f"{BASE}{ret.pk}/check/").json()["status"] == "CHECKED"
    assert send(w.sk, "post", f"{BASE}{ret.pk}/submit/").status_code == 403  # the In-Charge submits
    done = send(ssae, "post", f"{BASE}{ret.pk}/submit/").json()
    assert done["status"] == "LOCKED" and done["locked_at"] and done["submitted_by_bn"]
    assert send(ssae, "post", f"{BASE}{ret.pk}/submit/").status_code == 409


def test_the_in_charge_checks_the_return_only_in_a_store_without_a_keeper(org, w):  # noqa: F811
    from core.rbac.models import RoleAssignment

    ret, ssae = make(w), client_for(w.incharge, org)
    assert send(ssae, "get", f"{BASE}{ret.pk}/").json()["may_check"] is False
    assert send(w.sk, "get", f"{BASE}{ret.pk}/").json()["may_check"] is True
    RoleAssignment.objects.filter(role__code="SK-CML").update(is_active=False)
    assert send(ssae, "get", f"{BASE}{ret.pk}/").json()["may_check"] is True
    assert send(ssae, "post", f"{BASE}{ret.pk}/check/").json()["status"] == "CHECKED"


def test_submit_mails_the_chain_with_the_pdf_and_the_excel_and_records_who(org, w):  # noqa: F811
    with_mail(w.aen, w.den)
    ret = run(w)
    done = send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/submit/").json()
    people = {x["user"] for x in done["sent_to"]}
    assert {str(w.aen.pk), str(w.den.pk)} <= people
    assert {w.aen.username, w.den.username} <= sent("br.return.submitted")
    row = found(Delivery.objects.filter(event_code="br.return.submitted", channel="EMAIL").first())
    files = services.papers(row)
    assert [f[0].rsplit(".", 1)[1] for f in files] == ["pdf", "xlsx"] and files[0][2].startswith(b"%PDF")
    assert services.papers(Delivery(event_code="br.return.reminder", ref_id=str(ret.pk))) == []


def test_a_locked_month_refuses_a_posting_and_a_back_dated_receipt(org, w):  # noqa: F811
    w.limit()
    ret = run(w)
    send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/submit/")
    doc = w.create(10)
    refused = w.go(doc["id"], "submit")  # it would count now, in the locked month
    assert refused.status_code == 400 and "month_locked" in str(refused.json())
    with pytest.raises(ValidationFailed):
        lock.assert_open(w.store.office, today())
    other_month = date(today().year - 1, 1, 15)
    lock.assert_open(w.store.office, other_month)  # a month with no locked return is open


def test_an_unsubmitted_return_is_flagged_after_the_due_date_and_still_sent(org, w):  # noqa: F811
    with_mail(w.aen, w.den)
    ret = make(w, due=today() - timedelta(days=1))
    other = Office.objects.exclude(pk=w.store.office.pk).filter(warehouse__isnull=False).first()
    assert services.sweep_due(office=other) == 0  # only the store that is asked for
    assert services.sweep_due() == 1
    ret.refresh_from_db()
    assert ret.status == ReturnStatus.NOT_SUBMITTED and ret.was_late and ret.sent_at
    assert {w.aen.username, w.den.username} <= sent("br.return.not_submitted")
    assert str(w.den.pk) in {x["user"] for x in ret.sent_to}
    assert services.sweep_due() == 0
    # still workable: check and submit later, flagged late
    assert send(w.sk, "post", f"{BASE}{ret.pk}/check/").status_code == 200
    late = send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/submit/").json()
    assert late["was_late"] and late["status"] == "LOCKED"


@pytest.mark.setting("br.return.send_not_submitted")
def test_with_send_not_submitted_off_only_the_flag_is_raised(org, w):  # noqa: F811
    w.set("br.return.send_not_submitted", False)
    ret = make(w, due=today() - timedelta(days=1))
    services.sweep_due()
    ret.refresh_from_db()
    assert ret.status == ReturnStatus.NOT_SUBMITTED and ret.sent_at is None and ret.sent_to == []


def test_reopen_goes_to_the_den_and_unlocks_the_month_when_approved(org, w):  # noqa: F811
    ret = run(w)
    ssae = client_for(w.incharge, org)
    send(ssae, "post", f"{BASE}{ret.pk}/submit/")
    assert send(ssae, "post", f"{BASE}{ret.pk}/reopen/", {"reason": " "}).status_code == 400
    asked = send(ssae, "post", f"{BASE}{ret.pk}/reopen/", {"reason": "A challan was missed."}).json()
    assert asked["status"] == "REOPEN_REQUESTED" and asked["reopen_reason"]
    assert (today().year, today().month) in lock.locked_months(w.store.office)  # still locked while it waits
    assert "br.return.reopen_requested" in {d.event_code for d in Delivery.objects.filter(recipient=w.den)}
    assert send(w.sk, "post", f"{BASE}{ret.pk}/reopen/", {"reason": "x"}).status_code == 403
    read = send(client_for(w.den, org), "get", f"/approvals/{ret.pk}/").json()  # what the DEN reads before answering
    assert [f["key"] for f in read["facts"]] == ["month", "reason"]
    assert read["facts"][0]["value_en"].isascii() and read["facts"][0]["value_en"] in read["detail_en"]
    answered = services.answer(w.den, w.org, ret.pk, "APPROVE", "ok")
    assert answered.status == ReturnStatus.REOPENED and answered.reopen_count == 1 and answered.locked_at is None
    assert lock.locked_months(w.store.office) == set()
    assert send(w.sk, "post", f"{BASE}{ret.pk}/check/").json()["status"] == "CHECKED"  # the cycle can run again


def test_a_return_has_a_memo_number_from_submit_until_it_is_opened_again(org, w):  # noqa: F811
    ret = run(w)
    assert ret.memo_no == ""  # a draft has none
    ssae = client_for(w.incharge, org)
    first = send(ssae, "post", f"{BASE}{ret.pk}/submit/").json()["memo_no"]
    entry = MemoEntry.objects.get(paper_type="monthly_return", paper_id=ret.pk)
    assert first == entry.number and entry.kind == "MONTHLY_RETURN" and entry.receiver_bn
    send(ssae, "post", f"{BASE}{ret.pk}/reopen/", {"reason": "A challan was missed."})
    services.answer(w.den, w.org, ret.pk, "APPROVE", "ok")
    ret.refresh_from_db()
    entry.refresh_from_db()
    assert ret.memo_no == "" and entry.state == "CANCELLED" and "A challan was missed." in entry.cancel_reason
    send(w.sk, "post", f"{BASE}{ret.pk}/check/")
    second = send(ssae, "post", f"{BASE}{ret.pk}/submit/").json()["memo_no"]
    assert second.rsplit(".", 1)[0] == first.rsplit(".", 1)[0]
    assert int(second.rsplit(".", 1)[1]) == entry.seq + 1


def test_the_approver_answers_a_reopen_from_the_monthly_return_endpoint(org, w):  # noqa: F811
    ret = run(w)
    ssae = client_for(w.incharge, org)
    send(ssae, "post", f"{BASE}{ret.pk}/submit/")
    send(ssae, "post", f"{BASE}{ret.pk}/reopen/", {"reason": "Mistake"})
    den = client_for(w.den, org)
    assert send(ssae, "post", f"{BASE}{ret.pk}/answer/", {"action": "APPROVE"}).status_code == 403
    assert send(den, "post", f"{BASE}{ret.pk}/answer/", {"action": "MAYBE"}).status_code == 400
    assert send(den, "post", f"{BASE}{ret.pk}/answer/", {"action": "REJECT"}).status_code == 400  # a reason is needed
    done = send(den, "post", f"{BASE}{ret.pk}/answer/", {"action": "APPROVE"}).json()
    assert done["status"] == "REOPENED"


def test_a_refused_reopen_keeps_the_month_locked(org, w):  # noqa: F811
    ret = run(w)
    ssae = client_for(w.incharge, org)
    send(ssae, "post", f"{BASE}{ret.pk}/submit/")
    send(ssae, "post", f"{BASE}{ret.pk}/reopen/", {"reason": "Mistake"})
    with pytest.raises(ValidationFailed):
        services.answer(w.den, w.org, ret.pk, "REJECT", " ")
    refused = services.answer(w.den, w.org, ret.pk, "REJECT", "No.")
    assert refused.status == ReturnStatus.LOCKED and (today().year, today().month) in lock.locked_months(w.store.office)


def test_a_monitoring_officer_can_remind_a_store_that_is_late(org, w):  # noqa: F811
    ret = make(w)
    aen = client_for(w.aen, org)
    assert send(aen, "post", f"{BASE}{ret.pk}/remind/").status_code == 200
    assert Delivery.objects.filter(event_code="br.return.reminder", recipient=w.incharge).exists()
    send(w.sk, "post", f"{BASE}{ret.pk}/check/")
    send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/submit/")
    assert send(aen, "post", f"{BASE}{ret.pk}/remind/").status_code == 409


def test_the_list_detail_and_files_are_scoped_to_the_office(org, w):  # noqa: F811
    ret = make(w)
    listed = send(w.sk, "get", BASE).json()
    assert listed["count"] == 1 and listed["results"][0]["id"] == str(ret.pk)
    assert send(w.sk, "get", BASE + "?status=LOCKED").json()["count"] == 0
    detail = send(w.sk, "get", f"{BASE}{ret.pk}/").json()
    assert detail["pools"][0]["code"] == "IMP" and detail["will_send_to"]
    assert send(w.sk, "get", f"{BASE}{ret.pk}/file/")["Content-Type"] == "application/pdf"
    assert "spreadsheetml" in send(w.sk, "get", f"{BASE}{ret.pk}/file/?fmt=xlsx")["Content-Type"]
    stranger = client_for(holder(org, "SK-LKM"), org)
    assert send(stranger, "get", BASE).json()["count"] == 0
    for path in ("", "file/"):
        assert send(stranger, "get", f"{BASE}{ret.pk}/{path}").status_code == 404
    assert send(stranger, "post", f"{BASE}{ret.pk}/check/").status_code == 404
    assert Office.objects.filter(pk=ret.office_id).exists()


def test_the_ce_and_the_adg_are_mailed_the_submitted_return_by_default(org, w):  # noqa: F811
    ce, adg = holder(org, "CE-E"), holder(org, "ADG-INFRA-HQ")
    ret = run(w)
    send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/submit/")
    got = {d.recipient_id for d in Delivery.objects.filter(event_code="br.return.submitted", channel="EMAIL")}
    assert {ce.pk, adg.pk, w.aen.pk, w.den.pk} <= got


def test_the_check_refuses_documents_still_waiting_and_a_changed_opening(org, w, monkeypatch):  # noqa: F811
    from types import SimpleNamespace as NS
    from unittest import mock

    from apps.br_reports import bre1730, services
    from core.common.exceptions import ValidationFailed

    ret = make(w)
    row = NS(item_code="PW-1", grade="NEW", opening=D(5), closing=D(7))
    section = NS(pool_code="IMP", rows=[row])
    last_month = NS(
        sections=[NS(pool_code="IMP", rows=[NS(item_code="PW-1", grade="NEW", opening=D(1), closing=D(9))])]
    )
    this_month = NS(sections=[section])
    monkeypatch.setattr(bre1730, "build_return", lambda *a, **k: last_month)
    with pytest.raises(ValidationFailed) as caught:  # opening 5 but last month closed at 9
        services._check_continuity_and_open_documents(ret, this_month)
    assert caught.value.details[0]["code"] == "opening_mismatch"
    row.opening = D(9)
    services._check_continuity_and_open_documents(ret, this_month)  # equal: fine, no waiting documents in the lab
    with mock.patch("apps.br_store.models.BrIssueInfo.objects") as issues:
        issues.filter.return_value.count.return_value = 2
        with pytest.raises(ValidationFailed) as caught:
            services._check_continuity_and_open_documents(ret, this_month)
    assert caught.value.details[0]["code"] == "open_documents"  # D-BR-048 (14)


def test_what_waits_today_does_not_hold_up_the_return_of_an_earlier_month(org, w):  # noqa: F811
    """An issue of 25 December that was not finished refused the check of November's return (D-BR-101)."""
    from apps.br_store.models import BrIssueInfo

    w.go(w.create(10)["id"], "submit")
    waiting = BrIssueInfo.objects.get(stage="READY")
    last_day = today().replace(day=1) - timedelta(days=1)
    ret = make(w, year=last_day.year, month=last_day.month)
    assert send(w.sk, "post", f"{BASE}{ret.pk}/check/").status_code == 200
    MonthlyReturn.objects.filter(pk=ret.pk).update(status=ReturnStatus.DRAFT)
    BrIssueInfo.objects.filter(pk=waiting.pk).update(real_date=last_day)
    refused = send(w.sk, "post", f"{BASE}{ret.pk}/check/")  # it counts in that month: finish it first
    assert refused.status_code == 400 and refused.json()["error"]["details"][0]["code"] == "open_documents"
