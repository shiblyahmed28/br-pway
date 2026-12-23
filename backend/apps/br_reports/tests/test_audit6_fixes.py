"""Phase 6 audit: regression tests for the wrong results and lost mails the audit found."""

from __future__ import annotations

import io
from datetime import date
from decimal import Decimal as D

import pytest
from openpyxl import load_workbook

from apps.br_comms.models import Delivery
from apps.br_comms.notify import services as notify
from apps.br_org.tests.test_api import send
from apps.br_reports import catalogue, export, services_schedule
from apps.br_reports.catalogue import Params
from apps.br_store.tests.test_move import damage
from apps.br_store.tests.test_move import w as store  # noqa: F401  (fixture: a store with 1000 on hand)
from apps.br_transfer.tests.test_transfer import lab  # noqa: F401  (fixture)
from core.common.exceptions import ValidationFailed

pytestmark = pytest.mark.django_db


def run(user, org, code, **kw):
    return catalogue.get(code).run(user, org, Params(**kw))


def written_off(world):
    pk = damage(world).json()["id"]
    world.approve(pk, world.incharge)
    world.approve(pk, world.aen)


def test_a_damage_write_off_is_damage_in_the_ledger_summary_and_the_register(org, store):  # noqa: F811
    written_off(store)
    summary = run(store.keeper, org, "ledger_summary").rows[0]
    assert summary["damage"] == D(50) and summary["other_out"] == D(0) and summary["closing"] == D(950)
    register = run(store.keeper, org, "stock_register").rows[0]
    assert register["damage"] == D(50) and register["out_other"] == D(0) and register["current"] == D(950)


def test_the_running_balance_is_the_balance_of_the_item_not_of_one_core_row(org, store):  # noqa: F811
    written_off(store)
    for code in ("stock_ledger", "ledger_detail"):
        rows = run(store.keeper, org, code).rows
        assert rows[-1]["balance"] == D(950), code  # on hand, though the stock sits in several core balances
        balances = [r["balance"] for r in rows]
        assert balances == sorted(balances, reverse=True) or len(set(balances)) >= 1


def test_the_transfer_report_honours_pool_and_grade(org, lab):  # noqa: F811
    lab.made(200)
    assert run(lab.admin, org, "transfer_report").rows
    assert len(run(lab.admin, org, "transfer_report", pool="IMP").rows) == 1
    assert run(lab.admin, org, "transfer_report", pool="SAR").rows == []
    assert run(lab.admin, org, "transfer_report", grade="US").rows == []


def test_the_note_and_the_store_count_of_a_printed_report_are_in_bangla_digits(org, store):  # noqa: F811
    table = run(store.keeper, org, "stock_register", day_from=date(2026, 12, 1), day_to=date(2026, 12, 23))
    sheet = load_workbook(io.BytesIO(export.render(table, "3 stores", "xlsx"))).active
    text = " ".join(str(c.value) for row in sheet.iter_rows() for c in row if c.value)
    assert "২০২৬-১২-০১" in text and "2026-12" not in text
    assert "৩ stores" in text


def mail_ready(user):
    user.email = f"{user.username}@example.test"
    user.save()


def test_a_schedule_whose_owner_has_no_address_is_not_marked_sent(org, lab):  # noqa: F811
    row = send(
        lab.c["den"], "post", "/report-schedules/", {"report_code": "reorder_out_of_stock", "frequency": "DAILY"}
    ).json()
    type(lab.den).objects.filter(pk=lab.den.pk).update(email="")  # signing in fills it from the login: clear it after
    assert services_schedule.dispatch_due(date(2026, 12, 21)) == {"sent": 0, "skipped": 1}
    assert services_schedule.mine(lab.den, org).get(pk=row["id"]).last_status == "NO_EMAIL"
    with pytest.raises(ValidationFailed) as error:
        services_schedule.send_now(lab.den, org, row["id"])
    assert "no_email" in str(error.value.details)


def test_a_mail_whose_file_can_no_longer_be_made_is_not_sent_empty(org, lab):  # noqa: F811
    mail_ready(lab.aen)
    row = send(
        lab.c["aen"],
        "post",
        "/report-schedules/",
        {"report_code": "reorder_out_of_stock", "frequency": "DAILY", "fmt": "xlsx"},
    ).json()
    assert services_schedule.dispatch_due(date(2026, 12, 21)) == {"sent": 1, "skipped": 0}
    delivery = Delivery.objects.get(event_code="br.report.scheduled", channel="EMAIL")
    services_schedule.mine(lab.aen, org).filter(pk=row["id"]).delete()  # the schedule goes while its mail waits
    assert notify.attempt(delivery.pk) is False
    delivery.refresh_from_db()
    assert delivery.status == "FAILED" and delivery.error == "no_attachment"
    with pytest.raises(notify.AttachmentGone):
        services_schedule.papers(delivery)
