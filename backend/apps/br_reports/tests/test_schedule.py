"""6.6: scheduled e-mail reports. The report is built for each recipient as that recipient: an office outside their
scope never appears in their copy, a person who lost the right gets nothing, and a schedule is private to its owner."""

from __future__ import annotations

import io
from datetime import date, timedelta

import pytest
from openpyxl import load_workbook

from apps.br_comms.models import Delivery
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import services_catalogue, services_schedule
from apps.br_reports.models import ReportSchedule
from apps.br_reports.tests.test_monthly_return import with_mail
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)
from core.common.exceptions import ValidationFailed
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db
BASE = "/report-schedules/"
CODE = "reorder_out_of_stock"


def make(who, **more):
    body = {"report_code": CODE, "fmt": "xlsx", "frequency": "WEEKLY", "weekday": 0, **more}
    return send(who, "post", BASE, body)


def offices(user, org):
    from apps.br_reports.catalogue import get

    report = get(CODE)
    assert report is not None
    return {r["office"] for r in report.run(user, org, services_catalogue.params_from({})).rows}


def sheet_rows(files):
    assert len(files) == 1 and files[0][0].endswith(".xlsx")
    return load_workbook(io.BytesIO(files[0][2])).active.max_row


def test_a_person_makes_lists_changes_and_removes_their_own_schedule(org, lab):  # noqa: F811
    made = make(lab.c["aen"])
    assert made.status_code == 201, made.json()
    row = made.json()
    assert row["report_code"] == CODE and row["frequency"] == "WEEKLY" and row["active"] and row["last_sent_on"] is None
    assert [x["id"] for x in send(lab.c["aen"], "get", BASE).json()["results"]] == [row["id"]]
    changed = send(
        lab.c["aen"], "patch", f"{BASE}{row['id']}/", {"frequency": "MONTHLY", "day_of_month": 5, "active": False}
    )
    assert (
        changed.status_code == 200 and changed.json()["frequency"] == "MONTHLY" and changed.json()["day_of_month"] == 5
    )
    assert changed.json()["active"] is False
    assert send(lab.c["aen"], "delete", f"{BASE}{row['id']}/").status_code == 204
    assert ReportSchedule.objects.count() == 0


def test_a_schedule_is_private_to_its_owner(org, lab):  # noqa: F811
    row = make(lab.c["aen"]).json()
    assert send(lab.c["den"], "get", BASE).json()["results"] == []
    for method in ("get", "patch", "delete", "post"):
        path = f"{BASE}{row['id']}/" + ("send/" if method == "post" else "")
        assert send(lab.c["den"], method, path, {} if method in ("patch", "post") else None).status_code == 404
    assert ReportSchedule.objects.count() == 1


def test_a_schedule_needs_the_permission_and_a_report_the_person_may_open(org, lab):  # noqa: F811
    assert make(lab.c["sk_cml"]).status_code == 403  # a Store Keeper has no right to schedule
    assert make(lab.c["aen"], report_code="nope").status_code == 400
    assert make(lab.c["aen"], frequency="HOURLY").status_code == 400
    assert make(lab.c["aen"], fmt="exe").status_code == 400
    assert make(lab.c["aen"], day_of_month=40).status_code == 400
    assert make(lab.c["aen"], weekday=7).status_code == 400
    assert ReportSchedule.objects.count() == 0


def test_the_dispatcher_mails_only_what_is_due_and_only_once_a_day(org, lab):  # noqa: F811
    with_mail(lab.aen, lab.den)
    monday = date(2026, 12, 21)
    assert monday.weekday() == 0
    weekly = ReportSchedule.objects.get(pk=make(lab.c["aen"], weekday=0).json()["id"])
    daily = ReportSchedule.objects.get(pk=make(lab.c["den"], frequency="DAILY").json()["id"])
    monthly = ReportSchedule.objects.get(pk=make(lab.c["den"], frequency="MONTHLY", day_of_month=21).json()["id"])
    other = ReportSchedule.objects.get(pk=make(lab.c["aen"], weekday=3).json()["id"])
    off = ReportSchedule.objects.get(pk=make(lab.c["den"], frequency="DAILY").json()["id"])
    off.active = False
    off.save()
    assert services_schedule.dispatch_due(monday) == {"sent": 3, "skipped": 0}
    mails = Delivery.objects.filter(event_code="br.report.scheduled", channel="EMAIL")
    assert mails.count() == 3 and {m.recipient_id for m in mails} == {lab.aen.pk, lab.den.pk}
    for row in (weekly, daily, monthly):
        row.refresh_from_db()
        assert row.last_sent_on == monday and row.last_status == "SENT"
    other.refresh_from_db()
    assert other.last_sent_on is None
    assert services_schedule.dispatch_due(monday) == {"sent": 0, "skipped": 0}  # run twice in a day: nothing again
    assert services_schedule.dispatch_due(monday + timedelta(days=1)) == {"sent": 1, "skipped": 0}  # the daily one


def test_each_recipient_gets_only_their_own_scope(org, lab):  # noqa: F811
    lab.reorder(10**6, "LKM")  # Laksam holds the stock in this lab
    elsewhere = holder(org, "AEN-DA")  # a sub-division that has no part in Laksam
    assert offices(lab.den, org) == {"SSAE/WAY-LKM"} and offices(elsewhere, org) == set()  # the premise
    make(lab.c["den"])
    make(client_for(elsewhere, org))
    services_schedule.dispatch_due(date(2026, 12, 21))
    got = {}
    for mail in Delivery.objects.filter(event_code="br.report.scheduled", channel="EMAIL"):
        got[mail.recipient_id] = sheet_rows(services_schedule.papers(mail))
    assert set(got) == {lab.den.pk, elsewhere.pk}
    assert got[elsewhere.pk] < got[lab.den.pk]  # the outsider's file has no line of the store they cannot see


def test_a_person_who_lost_the_right_gets_nothing_and_the_schedule_says_so(org, lab):  # noqa: F811
    row = ReportSchedule.objects.get(pk=make(lab.c["aen"]).json()["id"])
    lab.aen.is_active = False
    lab.aen.save()
    assert services_schedule.dispatch_due(date(2026, 12, 21)) == {"sent": 0, "skipped": 1}
    row.refresh_from_db()
    assert row.last_status == "LOST_RIGHT" and not Delivery.objects.filter(event_code="br.report.scheduled").exists()
    assert row.active is False  # switched off and listed, not left on silently (D-BR-048 (13))


def test_the_file_is_made_in_the_chosen_format_with_the_chosen_filters(org, lab):  # noqa: F811
    with_mail(lab.aen, lab.den)
    lab.reorder(10**6, "CML")
    lab.reorder(10**6, "LKM")
    row = make(lab.c["den"], fmt="pdf", params={"office": "SSAE/WAY-CML", "junk": "x"}).json()
    assert row["params"] == {"office": "SSAE/WAY-CML"}  # only the known filters are kept
    services_schedule.dispatch_due(date(2026, 12, 21))
    ReportSchedule.objects.filter(pk=row["id"]).update(last_sent_on=None)
    services_schedule.send_now(lab.den, org, ReportSchedule.objects.get(pk=row["id"]).pk)
    mail = Delivery.objects.filter(event_code="br.report.scheduled", channel="EMAIL").latest("created_at")
    files = services_schedule.papers(mail)
    assert files[0][0].endswith(".pdf") and files[0][2].startswith(b"%PDF")
    assert services_schedule.papers(Delivery(event_code="br.return.reminder", ref_id=str(row["id"]))) == []


def test_send_now_mails_at_once_and_does_not_move_the_schedule(org, lab):  # noqa: F811
    with_mail(lab.aen, lab.den)
    row = make(lab.c["aen"]).json()
    res = send(lab.c["aen"], "post", f"{BASE}{row['id']}/send/")
    assert res.status_code == 200 and res.json()["last_sent_on"] is None
    assert Delivery.objects.filter(event_code="br.report.scheduled", recipient=lab.aen, channel="EMAIL").count() == 1


def test_the_scheduled_report_event_is_in_the_catalogue_and_mails_only_the_subject(org, lab):  # noqa: F811
    from apps.br_comms.models import MatrixCell

    cells = MatrixCell.objects.filter(event_code="br.report.scheduled", enabled=True)
    assert {(c.recipient_kind, c.channel) for c in cells} == {("SUBJECT", "EMAIL")}
    with pytest.raises(ValidationFailed):
        services_schedule.create(lab.aen, org, {"report_code": "nope"})


def test_a_den_may_set_a_schedule_for_another_person_and_an_aen_may_not(org, lab):  # noqa: F811
    made = make(lab.c["den"], owner=str(lab.aen.pk))
    assert made.status_code == 201, made.content
    row = ReportSchedule.objects.get(pk=made.json()["id"])
    assert row.owner_id == lab.aen.pk and row.created_by_id == lab.den.pk
    assert any(x["id"] == str(row.pk) for x in send(lab.c["den"], "get", BASE).json()["results"])  # the DEN sees it
    assert any(x["id"] == str(row.pk) for x in send(lab.c["aen"], "get", BASE).json()["results"])  # so does its owner
    assert make(lab.c["aen"], owner=str(lab.den.pk)).status_code == 403  # D-BR-048 (13)


@pytest.mark.setting("br.jobs.report_hour", "br.jobs.return_hour")
def test_the_daily_jobs_wake_every_hour_but_work_only_in_the_hour_of_the_setting(org, monkeypatch):
    """6.6: `br.jobs.report_hour` and `br.jobs.return_hour` decide the hour (D-BR-053)."""
    import datetime as dt
    from zoneinfo import ZoneInfo

    from django.utils import timezone

    from apps.br_reports import services_schedule, tasks

    calls: list[int] = []

    def sending() -> dict[str, int]:
        calls.append(1)
        return {"sent": 0}

    monkeypatch.setattr(services_schedule, "dispatch_due", sending)
    at = lambda h: monkeypatch.setattr(  # noqa: E731
        timezone, "localtime", lambda *a, **k: dt.datetime(2026, 12, 24, h, 5, tzinfo=ZoneInfo("Asia/Dhaka"))
    )
    at(6)
    assert tasks.dispatch_scheduled() == {"skipped": 1} and calls == []  # default hour is 07
    at(7)
    assert tasks.dispatch_scheduled() == {"sent": 0} and calls == [1]
    at(8)
    assert tasks.dispatch_scheduled() == {"skipped": 1} and calls == [1]  # once a day: the 08:00 wake does nothing
    from django.core.cache import cache

    cache.clear()  # a day on which the 07:00 wake was missed (the worker was down): the next wake catches up
    at(9)
    assert tasks.dispatch_scheduled() == {"sent": 0} and calls == [1, 1]


def test_the_den_picks_people_of_the_own_offices_without_the_hr_list(org, lab):  # noqa: F811
    """Chrome walk 6: the picker read the HR list, which a DEN may not open, so the page showed an error."""
    from apps.br_org.models import Employee, Office
    from apps.br_org.selectors import office_qs

    mine = office_qs(lab.den, org, "br.reports.view")
    outside = Office.objects.filter(organization=org, level__code="SSAEWAY").exclude(pk__in=mine.values("pk")).first()
    assert outside is not None
    Employee.objects.filter(pk=lab.checker.pk).update(user=lab.aen)  # Salam, Cumilla
    Employee.objects.filter(pk=lab.man.pk).update(user=lab.sk_lkm, office=outside)  # Karim, another division
    res = send(lab.c["den"], "get", BASE + "people/")
    assert res.status_code == 200
    ids = {p["user_id"] for p in res.json()}
    assert str(lab.aen.pk) in ids and str(lab.sk_lkm.pk) not in ids
    assert set(res.json()[0]) == {"user_id", "name_bn", "name_en", "designation_name_bn", "designation_name_en"}
    found = send(lab.c["den"], "get", BASE + "people/?q=karim").json()
    assert str(lab.sk_lkm.pk) not in {p["user_id"] for p in found}
    assert [p["name_en"] for p in send(lab.c["den"], "get", BASE + "people/?q=sala").json()] == ["Salam"]
    assert send(lab.c["aen"], "get", BASE + "people/").status_code == 403
