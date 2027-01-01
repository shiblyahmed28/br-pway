"""14.4: every submit is kept as it was sent; who receives it; what still waits is shown; the jobs run twice and catch
up after the server stood still."""

from __future__ import annotations

import io
from datetime import date, datetime, timedelta
from decimal import Decimal as D

import pytest
from django.apps import apps as django_apps
from django.core.cache import cache
from django.utils import timezone
from openpyxl import load_workbook

from apps.br_comms.models import Delivery
from apps.br_org.models import Office
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import bre1730, bre_render, selectors, services, services_versions, tasks
from apps.br_reports.models import MonthlyReturn, ReturnStatus, ReturnVersion
from apps.br_reports.tests.test_monthly_return import BASE, make, run, sent, today, with_mail
from apps.br_store.models import BrIssueInfo, BrReceiptInfo
from apps.br_store.tests.test_direct_out import w  # noqa: F401  (fixture)
from apps.br_store.tests.test_stock_in import go
from apps.br_store.tests.test_stock_in import make as receipt
from apps.inventory.models import InventoryMovement
from core.common.exceptions import NotFoundError
from core.files.adapters.storage import MockFileStorage
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db
SENT = "br.return.submitted"


@pytest.fixture(autouse=True)
def _clean():
    cache.clear()
    MockFileStorage.clear()


@pytest.fixture
def drawn(monkeypatch):
    """The files as short texts that say what was in the ledger and who signed; drawing the real ones takes seconds."""
    made: list[str] = []

    def text(kind):
        def draw(ret, *_pool):
            rows = [f"{r.item_code}={r.closing.normalize():f}" for s in ret.sections for r in s.rows]
            made.append(kind)
            return f"{kind} {ret.memo_no} {' '.join(rows)}".encode()

        return draw

    monkeypatch.setattr(bre_render, "pdf", text("pdf"))
    monkeypatch.setattr(bre_render, "xlsx", text("xlsx"))
    return made


def submitted(w, org, ret=None):  # noqa: F811
    ret = ret or make(w)
    assert send(w.sk, "post", f"{BASE}{ret.pk}/check/").status_code == 200
    assert send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/submit/").status_code == 200
    ret.refresh_from_db()
    return ret


def reopened(w, org, ret, reason="A challan was missed."):  # noqa: F811
    asked = send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/reopen/", {"reason": reason})
    assert asked.status_code == 200
    services.answer(w.den, org, ret.pk, "APPROVE", "ok")
    ret.refresh_from_db()
    assert ret.status == ReturnStatus.REOPENED
    return ret


def mail_of(ret, version):
    return found(Delivery.objects.filter(event_id=version.event_id, channel="EMAIL", recipient__isnull=False).first())


# ---------------------------------------------------------------- every submit is kept
def test_the_kept_files_are_the_paper_and_the_excel_of_the_month(org, w):  # noqa: F811
    w.stock(100)
    ret = submitted(w, org)
    name, pdf = services_versions.paper(ret, "pdf")
    assert name == f"BRE1730-CML-{ret.year}-{ret.month:02d}.pdf" and pdf.startswith(b"%PDF")
    _, xlsx = services_versions.paper(ret, "xlsx")
    cells = [c for sheet in load_workbook(io.BytesIO(xlsx)) for row in sheet.values for c in row if c]
    assert any("১০০" in str(c) for c in cells)
    version = ret.versions.get()
    assert version.stored_at and len(version.pdf_sha256) == len(version.xlsx_sha256) == 64
    assert MockFileStorage.files[version.pdf_file] == pdf


def test_submit_open_again_and_send_again_keeps_both_versions(org, w, drawn):  # noqa: F811
    with_mail(w.aen, w.den)
    w.stock(100)
    ret = submitted(w, org)
    first = ret.versions.get()
    assert (first.number, first.memo_no, first.submitted_by, first.stored_at) == (1, ret.memo_no, w.incharge, None)
    assert {x["user"] for x in first.sent_to} >= {str(w.aen.pk), str(w.den.pk)}
    ret = reopened(w, org, ret)  # nobody had opened the files yet: they are made before a figure can change
    first.refresh_from_db()
    assert first.stored_at and first.reopened_by == w.den and first.reopen_reason == "A challan was missed."
    w.stock(50)
    ret = submitted(w, org, ret)
    old, new = ret.versions.all()
    before, after = (services_versions.file(v, "pdf")[1].decode() for v in (old, new))
    assert "=2100" in before and "=2150" in after and old.memo_no in before and new.memo_no in after
    assert services_versions.file(new, "xlsx")[0].endswith("-v2.xlsx")

    sk = w.sk
    shown = send(sk, "get", f"{BASE}{ret.pk}/").json()["versions"]
    assert [v["number"] for v in shown] == [2, 1] and shown[0]["reopened_at"] is None
    assert shown[1]["reopen_reason"] == "A challan was missed." and shown[1]["reopened_by_en"]
    url = f"{BASE}{ret.pk}/file/?fmt=pdf"
    assert send(sk, "get", f"{url}&version=1").content.decode() == before
    assert send(sk, "get", f"{url}&version=2").content.decode() == after
    assert send(sk, "get", url).content.decode() == after  # a submitted month gives what was sent
    assert send(sk, "get", f"{url}&version=3").status_code == 404
    assert send(sk, "get", f"{url}&version=x").status_code == 400
    # a mail of the first submit that leaves late still carries the first papers
    assert services.papers(mail_of(ret, old))[0][2].decode() == before
    assert services.papers(mail_of(ret, new))[0][2].decode() == after


def test_an_open_month_shows_the_ledger_and_not_what_was_sent(org, w, drawn):  # noqa: F811
    w.stock(100)
    ret = reopened(w, org, submitted(w, org))
    w.stock(50)
    assert b"=2150" in services_versions.paper(ret, "pdf")[1]


def test_the_files_are_made_once_and_never_after_the_month_was_opened(org, w, drawn):  # noqa: F811
    ret = submitted(w, org)
    version = ret.versions.get()
    services_versions.keep(version)  # not refreshed: a second worker with the old row finds the files
    services_versions.keep(version)
    assert drawn == ["pdf", "xlsx"]
    late = make(w, year=ret.year - 1)
    lost = ReturnVersion.objects.create(organization=org, monthly_return=late, number=1)
    with pytest.raises(NotFoundError):
        services_versions.keep(lost)


def test_a_failed_drawing_leaves_no_file_behind_and_is_tried_again(org, w, drawn, monkeypatch):  # noqa: F811
    ret = submitted(w, org)
    good = bre_render.xlsx

    def broken(*_):
        raise RuntimeError("no memory")

    monkeypatch.setattr(bre_render, "xlsx", broken)
    assert services_versions.keep_missing() == 0
    assert MockFileStorage.files == {} and ret.versions.get().stored_at is None
    monkeypatch.setattr(bre_render, "xlsx", good)
    assert tasks.keep_return_files() == {"kept": 1} and tasks.keep_return_files() == {"kept": 0}
    assert len(MockFileStorage.files) == 2


def test_the_worker_makes_the_files_after_the_submit(org, w, drawn, django_capture_on_commit_callbacks):  # noqa: F811
    with django_capture_on_commit_callbacks(execute=True):
        ret = submitted(w, org)
    assert ret.versions.get().stored_at
    assert tasks.keep_return_files("00000000-0000-0000-0000-000000000000") == {"kept": 0}


def test_a_kept_file_that_is_gone_is_a_404_and_not_a_new_paper(org, w, drawn):  # noqa: F811
    ret = submitted(w, org)
    services_versions.keep(ret.versions.get())
    MockFileStorage.clear()
    assert send(w.sk, "get", f"{BASE}{ret.pk}/file/").status_code == 404
    assert drawn == ["pdf", "xlsx"]


def test_an_earlier_version_is_only_for_people_who_see_the_store(org, w, drawn):  # noqa: F811
    ret = submitted(w, org)
    url = f"{BASE}{ret.pk}/file/?version=1"
    assert send(client_for(w.den, org), "get", url).status_code == 200
    assert send(client_for(holder(org, "SK-LKM"), org), "get", url).status_code == 404


def test_a_return_submitted_before_this_step_gets_its_version(org, w):  # noqa: F811
    from importlib import import_module

    ret = make(w, status=ReturnStatus.LOCKED)
    MonthlyReturn.objects.filter(pk=ret.pk).update(reopen_count=1, memo_no="54.7", submitted_by=w.incharge)
    make(w, year=ret.year - 1)  # a draft gets none
    step = import_module("apps.br_reports.migrations.0006_versions_of_sent_returns")
    step.add_versions(django_apps, None)
    step.add_versions(django_apps, None)
    version = ReturnVersion.objects.get()
    assert (version.monthly_return, version.number, version.memo_no) == (ret, 2, "54.7")


# ---------------------------------------------------------------- who receives it (CO-234)
@pytest.mark.setting("br.return.recipients")
@pytest.mark.parametrize(
    ("level", "roles"),
    [("sub_division", ["aen", "saen"]), ("division", ["den"]), ("zone", ["ce"]), ("hq", ["adg"])],
)
def test_a_level_that_was_taken_out_gets_no_return(org, w, level, roles):  # noqa: F811
    people = {
        "aen": w.aen, "saen": holder(org, "SAEN-CML"), "den": w.den, "ce": holder(org, "CE-E"),
        "adg": holder(org, "ADG-INFRA-HQ"),
    }  # fmt: skip
    with_mail(*people.values())
    everyone = {u.username for u in people.values()}
    out = {people[r].username for r in roles}
    ret = run(w)

    def will():
        ids = {x["user"] for x in selectors.will_send_to(ret)}
        return {name for name, u in ((u.username, u) for u in people.values()) if str(u.pk) in ids}

    assert will() == everyone  # the default: all four levels
    w.set("br.return.recipients", sorted(set(services.LEVELS) - {level}))
    assert will() == everyone - out
    done = send(client_for(w.incharge, org), "post", f"{BASE}{ret.pk}/submit/").json()
    assert sent(SENT) & everyone == everyone - out
    assert not Delivery.objects.filter(event_code=SENT, recipient__username__in=out).exists()  # no message either
    assert not {str(people[r].pk) for r in roles} & {x["user"] for x in done["sent_to"]}


def test_a_level_that_was_taken_out_hears_of_a_missing_return_but_gets_no_draft(org, w):  # noqa: F811
    with_mail(w.aen, w.den)
    w.set("br.return.recipients", ["division", "hq", "zone"])
    make(w, due=today() - timedelta(days=1))
    services.sweep_due()
    code = "br.return.not_submitted"
    assert w.den.username in sent(code) and w.aen.username not in sent(code)
    assert Delivery.objects.filter(event_code=code, recipient=w.aen, channel="IN_APP").exists()


# ---------------------------------------------------------------- what still waits
def test_papers_that_wait_are_shown_with_a_link_and_do_not_hold_up_the_return(org, w):  # noqa: F811
    w.stock(100)
    last_day = today().replace(day=1) - timedelta(days=1)
    ret = make(w, year=last_day.year, month=last_day.month)
    w.go(w.create(10)["id"], "submit")
    issue = BrIssueInfo.objects.get(stage="READY")
    assert go(w, receipt(w, header={"received_on": today().isoformat()})["id"], "submit").status_code == 200

    def waiting(user):
        return send(client_for(user, org), "get", f"{BASE}{ret.pk}/").json()["waiting"]

    assert waiting(w.keeper) == []  # both are of this month
    BrIssueInfo.objects.filter(pk=issue.pk).update(real_date=last_day)
    BrReceiptInfo.objects.update(received_on=last_day)
    rows = {x["kind"]: x for x in waiting(w.keeper)}
    assert set(rows) == {"ISSUE", "RECEIPT"} and rows["ISSUE"]["real_date"] == last_day.isoformat()
    assert (rows["ISSUE"]["who_bn"], rows["ISSUE"]["who_en"]) == ("রহিম", "Rahim")
    assert rows["ISSUE"]["stage"] == "READY" and rows["RECEIPT"]["who_en"]
    assert (rows["ISSUE"]["link"], rows["RECEIPT"]["link"]) == ("/br/out", "/br/in/list")
    asked = {x["kind"]: x["link"] for x in waiting(w.incharge)}  # the receipt waits for the SSAE
    assert asked["RECEIPT"] == f"/br/approvals?id={BrReceiptInfo.objects.get().document_id}"
    assert {x["link"] for x in waiting(w.den)} == {""}  # may see it, has no page for it

    ret = submitted(w, org, ret)
    assert ret.status == ReturnStatus.LOCKED and waiting(w.keeper) == []


def test_what_waited_counts_in_this_month_after_the_submit(org, w):  # noqa: F811
    """The late entry rule of 13.5: the submitted month keeps its figures."""
    from apps.br_store.tests.test_real_date import NOV_29, at, given, ready

    with at(date(2026, 11, 20)):
        w.stock(100)
    with at(date(2026, 12, 2)):
        ret = make(w, year=2026, month=11)
        pk = ready(w, given(w, NOV_29, 10))
        assert [x["kind"] for x in selectors.waiting_papers(ret, w.keeper)] == ["ISSUE"]
        submitted(w, org, ret)
        assert w.finish(pk).status_code == 200
        move = InventoryMovement.objects.select_related("txn").get(
            qty_delta=-10, warehouse_id=w.store.office.warehouse_id
        )
        assert (move.txn.real_date, move.counts_on) == (NOV_29, date(2026, 12, 2))
        november = bre1730.build_return(w.store.office, 2026, 11)
        assert [r.closing for s in november.sections for r in s.rows] == [D(100)]


# ---------------------------------------------------------------- the jobs
def months(w):  # noqa: F811
    return sorted(MonthlyReturn.objects.filter(office=w.store.office).values_list("year", "month"))


def test_months_missed_while_the_server_stood_still_are_drafted_later(org, w):  # noqa: F811
    office = w.store.office
    services.draft_all(date(2026, 9, 1), office)
    assert months(w) == [(2026, 8)]
    assert services.draft_all(date(2027, 1, 5), office) == 4 and services.draft_all(date(2027, 1, 5), office) == 0
    assert months(w) == [(2026, 8), (2026, 9), (2026, 10), (2026, 11), (2026, 12)]
    october = MonthlyReturn.objects.get(office=office, month=10)
    assert october.due_on == date(2026, 11, 20)
    assert (
        services.sweep_due(date(2027, 1, 5), office=office) == 4
    )  # August to November; December has time until the 20th


def test_an_older_missed_month_does_not_wait_for_the_draft_day(org, w):  # noqa: F811
    w.set("br.return.draft_day", 5)
    office = w.store.office
    services.draft_all(date(2026, 10, 6), office)
    assert services.draft_all(date(2026, 12, 2), office) == 1 and months(w) == [(2026, 9), (2026, 10)]


def test_a_store_has_returns_from_the_month_it_went_live(org, w):  # noqa: F811
    office = w.store.office
    Office.objects.filter(pk=office.pk).update(live_since=datetime(2026, 11, 12, tzinfo=bre1730.DHAKA))
    office.refresh_from_db()
    # no return yet, and the server stood still on 1 December
    assert services.draft_all(date(2027, 1, 2), office) == 2 and months(w) == [(2026, 11), (2026, 12)]


def test_the_reminder_goes_out_once_when_two_workers_run(org, w, monkeypatch):  # noqa: F811
    ret = make(w, due=date(2026, 12, 20))
    day = date(2026, 12, 16)
    real = services.emit

    def second_worker(*args, **kwargs):
        monkeypatch.setattr(services, "emit", real)
        assert services.remind_all(day) == 0  # started while the first was still sending
        return real(*args, **kwargs)

    monkeypatch.setattr(services, "emit", second_worker)
    assert services.remind_all(day) == 1
    told = Delivery.objects.filter(event_code="br.return.reminder", ref_id=str(ret.pk), recipient=w.keeper)
    assert told.filter(channel="IN_APP").count() == 1


def test_the_daily_job_is_done_only_when_it_ended_well(org, w, monkeypatch):  # noqa: F811
    from zoneinfo import ZoneInfo

    hour = {"now": 6}
    monkeypatch.setattr(
        timezone, "localtime",
        lambda value=None, *a, **k: value or datetime(2026, 12, 24, hour["now"], 5, tzinfo=ZoneInfo("Asia/Dhaka")),
    )  # fmt: skip
    real, runs = services.sweep_due, []

    def fails_once(*args, **kwargs):
        runs.append(1)
        if len(runs) == 1:
            raise RuntimeError("the database went away")
        return real(*args, **kwargs)

    monkeypatch.setattr(services, "sweep_due", fails_once)
    with pytest.raises(RuntimeError):
        tasks.monthly_return_daily()
    hour["now"] = 7
    assert "flagged" in tasks.monthly_return_daily()  # tried again an hour later
    hour["now"] = 8
    assert tasks.monthly_return_daily() == {"skipped": 1} and len(runs) == 2
