# ruff: noqa: E501
"""14.1: the memo numbers of a store: setting them, giving them to papers, the register and going live."""

from __future__ import annotations

import io
import uuid
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest
from django.db import transaction
from django.utils import timezone
from openpyxl import load_workbook

from apps.br_org import golive
from apps.br_org.models import Office, OfficeStatus
from apps.br_org.tests.test_api import error_code, get, send
from apps.br_org.tests.test_scope import holder
from apps.br_reports import challan, services_papers
from apps.br_reports.models import PaperPrint
from apps.br_store import selectors_memo, services_memo, services_reverse
from apps.br_store.models import BrIssueInfo, MemoAssignment, MemoEntry, MemoFile, MemoKind, MemoState
from apps.br_store.tests.test_direct_out import w  # noqa: F401
from core.audit.models import AuditLog
from core.common.exceptions import ConflictError, UnprocessableError, ValidationFailed
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db
SET, REGISTER = "/store-settings/memo/", "/memo-register/"
REAL = {"ministry": "৫৪", "department": "০১", "area": "০০০০", "office": "৯০৭", "subject": "৫৩", "serial": "০০৩", "year": "২৩"}  # fmt: skip
LONG = {"ministry": "54", "department": "01", "area": "0000", "office": "907", "branch": "001", "subject": "53", "serial": "0003", "year": "24"}  # fmt: skip


@pytest.fixture
def boss(org):
    return holder(org, "BR-ADMIN")


@pytest.fixture
def cml(org):
    return Office.objects.get(organization=org, key="SSAE/WAY-CML")


@pytest.fixture
def fni(org):
    return Office.objects.get(organization=org, key="SSAE/WAY-FNI")


def body(office="SSAE/WAY-CML", *, kind="MAIN", digits=18, parts=REAL, start=None, reason="নতুন নম্বর"):
    return {"office": office, "kind": kind, "digits": digits, "parts": parts, "reason": reason,
            "valid_from": (start or services_memo.today()).isoformat()}  # fmt: skip


def bare(office):
    MemoAssignment.objects.filter(office=office).delete()
    MemoFile.objects.filter(office=office).delete()


def give(office, kind=MemoKind.CHALLAN, paper=None):
    with transaction.atomic():
        return services_memo.give(office, kind, ("transfer", paper or uuid.uuid4()), ("ক", "K"), actor=None)


def at(monkeypatch, year, month, day, hour, minute=0):
    moment = datetime(year, month, day, hour, minute, tzinfo=services_memo.DHAKA).astimezone(UTC)
    monkeypatch.setattr(timezone, "now", lambda: moment)


# ---------------------------------------------------------------- setting a number
def test_the_real_number_can_be_entered_and_prints_with_its_issue_number(org, boss, cml):
    bare(cml)
    parts = {**REAL, "office": "২০৭"}
    MemoAssignment.objects.filter(file__text="54.01.0000.207.53.003.23").delete()  # Tongi has it in the demo
    MemoFile.objects.filter(text="54.01.0000.207.53.003.23").delete()
    admin = client_for(boss, org)
    shown = send(admin, "post", SET + "?check=1", body(parts=parts))
    assert shown.status_code == 200 and shown.json()["preview_bn"] == "৫৪.০১.০০০০.২০৭.৫৩.০০৩.২৩.১"
    assert not MemoAssignment.objects.filter(office=cml).exists()  # a preview saves nothing
    assert send(admin, "post", SET, body(parts=parts)).status_code == 201
    given = give(cml)
    assert challan.bn_digits(given.number) == "৫৪.০১.০০০০.২০৭.৫৩.০০৩.২৩.১"


def test_both_formats_print_their_number_and_a_kind_may_have_its_own(org, boss, cml):
    """CO-226: the format and the number of each store are set on the settings page."""
    bare(cml)
    admin = client_for(boss, org)
    assert send(admin, "post", SET, body()).status_code == 201
    assert send(admin, "post", SET, body(kind="GATE_PASS", digits=22, parts=LONG)).status_code == 201
    assert give(cml, MemoKind.CHALLAN).number == "54.01.0000.907.53.003.23.1"
    assert give(cml, MemoKind.GATE_PASS).number == "54.01.0000.907.001.53.0003.24.1"
    # kinds under one number share its counter
    assert give(cml, MemoKind.TRANSFER_ORDER).number == "54.01.0000.907.53.003.23.2"
    assert give(cml, MemoKind.MONTHLY_RETURN).seq == 3
    page = get(admin, SET).json()
    store = next(s for s in page["stores"] if s["key"] == cml.key)
    assert {n["kind"]: (n["digits"], n["state"]) for n in store["numbers"]} == {
        "MAIN": (18, "IN_FORCE"), "GATE_PASS": (22, "IN_FORCE")}  # fmt: skip
    assert [sum(p["length"] for p in page["formats"][d]) for d in ("18", "22")] == [18, 22]
    entry = AuditLog.objects.filter(action="br_store.memo.set").latest("at")
    assert "নতুন নম্বর" in str(entry.changes)


@pytest.mark.parametrize(
    "change",
    [{"serial": "3"}, {"serial": "0003"}, {"office": "2a7"}, {"year": ""}, {"area": "٠٠٠٠"}],
)
def test_every_part_has_its_exact_length(org, boss, change):
    res = send(client_for(boss, org), "post", SET + "?check=1", body(parts={**REAL, **change}))
    assert res.status_code == 422 or res.status_code == 400
    assert f"parts.{next(iter(change))}" in str(res.json())


@pytest.mark.parametrize("wrong", [{"digits": 20}, {"kind": "LETTER"}, {"reason": " "}])
def test_a_wrong_format_kind_or_no_reason_is_refused(org, boss, wrong):
    before = MemoAssignment.objects.count()
    assert send(client_for(boss, org), "post", SET, {**body(), **wrong}).status_code in (400, 422)
    assert MemoAssignment.objects.count() == before


def test_two_stores_never_share_a_number_not_even_an_old_one(org, boss, cml, fni):
    bare(cml)
    admin = client_for(boss, org)
    assert send(admin, "post", SET, body()).status_code == 201
    give(cml)
    later = services_memo.today() + timedelta(days=1)
    assert send(admin, "post", SET, body(parts={**REAL, "office": "908"}, start=later)).status_code == 201
    res = send(admin, "post", SET, body(fni.key, kind="CHALLAN"))
    assert res.status_code in (400, 422) and "taken" in str(res.json())
    with pytest.raises(Exception, match="uniq_br_memo_file"), transaction.atomic():
        MemoFile.objects.create(organization=org, office=fni, digits=18, text="54.01.0000.907.53.003.23")


def test_a_change_starts_on_its_date_and_old_papers_keep_their_number(org, boss, cml, monkeypatch):
    bare(cml)
    at(monkeypatch, 2026, 5, 10, 12)
    services_memo.save_number(boss, org, cml, {**body(), "valid_from": date(2026, 1, 1)})
    old = give(cml)
    new = {**body(parts={**REAL, "office": "908"}), "valid_from": date(2026, 6, 1)}
    services_memo.save_number(boss, org, cml, new)
    at(monkeypatch, 2026, 5, 31, 23, 59)
    assert give(cml).number == "54.01.0000.907.53.003.23.2"
    at(monkeypatch, 2026, 6, 1, 0, 0)
    assert give(cml).number == "54.01.0000.908.53.003.23.1"
    old.refresh_from_db()
    assert old.number == "54.01.0000.907.53.003.23.1"
    with pytest.raises(ValidationFailed, match="today or later"):
        services_memo.save_number(boss, org, cml, {**new, "valid_from": date(2026, 5, 1)})
    with pytest.raises(ValidationFailed, match="there already"):
        services_memo.save_number(boss, org, cml, new)


def test_a_number_nobody_used_can_be_taken_back_and_is_free_again(org, boss, cml, fni):
    admin = client_for(boss, org)
    made = send(admin, "post", SET, body(kind="CHALLAN")).json()
    assert send(admin, "delete", f"{SET}{made['id']}/", {"reason": "ভুল"}).status_code == 204
    assert send(admin, "post", SET, body(fni.key, kind="CHALLAN")).status_code == 201


def test_a_number_on_a_paper_or_the_last_of_a_live_store_stays(org, boss, cml):
    row = MemoAssignment.objects.get(office=cml)
    with pytest.raises(ValidationFailed, match="live store"), transaction.atomic():
        services_memo.remove_number(boss, org, row.pk, "x")
    give(cml)
    with pytest.raises(ValidationFailed, match="already carry"), transaction.atomic():
        services_memo.remove_number(boss, org, row.pk, "x")
    assert MemoAssignment.objects.filter(pk=row.pk).exists()


@pytest.mark.parametrize("who", ["SSAE-CML", "SK-CML", "AEN-CML", "DEN1-CTG"])
def test_only_the_admin_sets_numbers(org, cml, who):
    client = client_for(holder(org, who), org)
    row = MemoAssignment.objects.get(office=cml)
    assert client.get("/api/v1/br" + SET).status_code == 403
    assert send(client, "post", SET, body()).status_code == 403
    assert send(client, "delete", f"{SET}{row.pk}/", {"reason": "x"}).status_code == 403


# ---------------------------------------------------------------- giving
def test_the_new_year_begins_at_one_by_the_clock_of_dhaka(cml, monkeypatch):
    at(monkeypatch, 2026, 12, 31, 23, 59)  # 17:59 in UTC
    assert [(e.year, e.seq) for e in (give(cml), give(cml))] == [(2026, 1), (2026, 2)]
    at(monkeypatch, 2027, 1, 1, 0, 0)  # still 31 December in UTC
    first = give(cml)
    assert (first.year, first.seq, first.given_on) == (2027, 1, date(2027, 1, 1))
    assert MemoEntry.objects.get(number=first.number, year=2027) == first
    assert MemoEntry.objects.get(number=first.number, year=2026) != first


def test_a_number_goes_back_when_the_paper_is_not_written(cml):
    assert give(cml).seq == 1
    with pytest.raises(ZeroDivisionError), transaction.atomic():
        services_memo.give(cml, MemoKind.CHALLAN, ("transfer", uuid.uuid4()), ("", ""), actor=None)
        raise ZeroDivisionError
    assert give(cml).seq == 2


def test_it_is_given_only_inside_a_transaction(cml, monkeypatch):
    # the name in the module, never the connection itself: undoing that would break every later test
    monkeypatch.setattr(services_memo, "connection", SimpleNamespace(in_atomic_block=False))
    with pytest.raises(RuntimeError):
        services_memo.give(cml, MemoKind.CHALLAN, ("transfer", uuid.uuid4()), ("", ""), actor=None)


def test_a_store_without_a_number_writes_no_challan(org, w, cml):  # noqa: F811
    w.stock(100)
    doc = w.create(10)
    bare(cml)
    with pytest.raises(UnprocessableError) as refused:
        give(cml)
    assert refused.value.code == "no_memo_number"
    w.go(doc["id"], "submit")
    res = w.finish(doc["id"])
    assert res.status_code == 422 and error_code(res) == "no_memo_number"
    assert BrIssueInfo.objects.get(document_id=doc["id"]).challan_no == ""


def test_a_stock_out_is_in_the_register_and_its_reversal_cancels_the_number(org, w, cml):  # noqa: F811
    w.stock(100)
    ids = [w.create(10)["id"] for _ in range(2)]
    for pk in ids:
        w.go(pk, "submit")
    numbers = [w.finish(pk).json()["challan_no"] for pk in ids]
    assert numbers == [f"{numbers[0][:-2]}.1", f"{numbers[0][:-2]}.2"]
    ask = services_reverse.ask(
        w.keeper, org, Office.objects.filter(pk=cml.pk), "direct_out", uuid.UUID(ids[0]), "ভুল মাল"
    )
    services_reverse._on_approved(w.aen, org, ask.pk, "")
    first, second = MemoEntry.objects.filter(office=cml).order_by("seq")
    assert (first.state, second.state) == (MemoState.CANCELLED, MemoState.GIVEN)
    assert first.cancel_reason == "রিভার্স: ভুল মাল" and first.number == numbers[0]
    assert selectors_memo.register_row(first)["cancel_reason_en"] == "Reversed: ভুল মাল"  # BUG-234
    assert (first.receiver_bn, first.receiver_en, first.kind) == ("রহিম", "Rahim", "CHALLAN")
    third = w.create(5)["id"]
    w.go(third, "submit")
    w.finish(third)
    assert MemoEntry.objects.filter(office=cml).latest("seq").seq == 3  # a cancelled number is not given again


def test_two_papers_with_the_same_number_have_their_own_public_page(org, w, cml, client):  # noqa: F811
    w.stock(100)
    doc = w.create(10)
    w.go(doc["id"], "submit")
    w.finish(doc["id"])
    info = BrIssueInfo.objects.get(document_id=doc["id"])
    data = challan.challan_for_issue(info)
    services_papers.printed(w.keeper, org, data, "http://x")
    key = PaperPrint.objects.get(paper_id=info.document_id).key
    second = w.create(20)
    w.go(second["id"], "submit")
    w.finish(second["id"])  # next January: the number of the first one comes back
    BrIssueInfo.objects.filter(document_id=second["id"]).update(challan_no=info.challan_no, challan_year=2099)
    page = client.get(f"/api/v1/br/verify/challan/{key}/")
    assert page.status_code == 200 and challan.bn_digits(data["number"]) in page.content.decode()
    old = challan.verification_code(data["number"])  # by the number alone nobody can say which one it is
    assert client.get(f"/api/v1/br/verify/challan/{old}/").status_code == 404


# ---------------------------------------------------------------- the register
def test_everybody_sees_the_register_of_their_own_stores_only(org, cml, fni):
    mine, theirs = give(cml), give(fni)
    keeper = client_for(holder(org, "SSAE-CML"), org)
    assert [r["number"] for r in get(keeper, REGISTER).json()["results"]] == [mine.number]
    assert get(keeper, REGISTER + "?office=SSAE/WAY-FNI").json()["results"] == []
    everybody = get(client_for(holder(org, "BR-ADMIN"), org), REGISTER).json()["results"]
    assert {r["number"] for r in everybody} == {mine.number, theirs.number}


def test_the_register_is_refused_without_the_right(org):
    client = client_for(holder(org, "REQ-CML"), org)
    assert client.get("/api/v1/br" + REGISTER).status_code == 403
    assert client.get("/api/v1/br" + REGISTER + "excel/").status_code == 403


def test_the_register_can_be_searched_and_goes_out_as_excel(org, cml):
    paper = uuid.uuid4()
    first, second = give(cml, paper=paper), give(cml, MemoKind.GATE_PASS)
    services_memo.cancel(None, "transfer", paper, "=1+1")
    client = client_for(holder(org, "SSAE-CML"), org)

    def found(query):
        return [r["number"] for r in get(client, f"{REGISTER}?{query}").json()["results"]]

    assert found("kind=GATE_PASS") == [second.number] and found("state=CANCELLED") == [first.number]
    assert found(f"year={first.year}") == [second.number, first.number] and found("year=1999") == []
    assert found("q=" + challan.bn_digits(second.number)) == [second.number]
    assert client.get(f"/api/v1/br{REGISTER}?year=abc").status_code in (400, 422)
    file = client.get(f"/api/v1/br{REGISTER}excel/")
    rows = list(load_workbook(io.BytesIO(file.content)).active.iter_rows(values_only=True))
    assert rows[0][0] == "স্মারক নম্বর" and [r[0] for r in rows[1:]] == [
        challan.bn_digits(x.number) for x in (second, first)
    ]
    assert rows[2][5] == "বাতিল" and rows[2][6] == "=1+1"


# ---------------------------------------------------------------- going live
def test_a_store_without_a_memo_number_cannot_go_live(org, boss, cml, monkeypatch):
    """CO-245."""
    for check in ("in_charge", "opening"):
        monkeypatch.setitem(golive._checks, check, golive.Check(check, "", "", lambda office: True))
    Office.objects.filter(pk=cml.pk).update(status=OfficeStatus.PREPARING, live_since=None)
    cml.refresh_from_db()
    bare(cml)
    with pytest.raises(ConflictError, match="memo number") as refused:
        golive.go_live(cml, actor=boss)
    assert refused.value.code == "not_ready"
    # one kind is not enough; a number that starts tomorrow is not either
    later = services_memo.today() + timedelta(days=1)
    client = client_for(boss, org)
    assert send(client, "post", SET, body(kind="CHALLAN")).status_code == 201
    assert send(client, "post", SET, body(start=later)).status_code == 201
    assert services_memo.is_set(cml) is False
    assert send(client, "post", SET, body()).status_code == 201
    assert golive.go_live(cml, actor=boss).status == OfficeStatus.LIVE
