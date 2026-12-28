"""3.4: opening stock per store: the lines, the approval chain through core's engine, posting and the lock, the Excel
template and import, and the office scope."""

from __future__ import annotations

import io
import uuid
from decimal import Decimal

import pytest
from openpyxl import Workbook, load_workbook

from apps.br_items import services, services_opening
from apps.br_items.models import OpeningSession
from apps.br_org.models import Office
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import error_code, send
from apps.br_org.tests.test_scope import holder
from apps.br_store import rulebook
from apps.masterdata import services as md
from apps.masterdata.models import UOM
from core.organizations.tests.fixtures import client_for
from core.settings_registry import services as settings_services

from .world import build_store

pytestmark = pytest.mark.django_db

CML = "SSAE/WAY-CML"
URL = f"/opening/{CML}/"


@pytest.fixture
def store(org):
    return build_store(org)


@pytest.fixture
def who(org):
    """Clients of the people of Cumilla: SK and SSAE of the store, AEN of the sub-division, SK of Laksam."""
    return {code: client_for(holder(org, code), org) for code in ("SK-CML", "SSAE-CML", "AEN-CML", "SK-LKM")}


def line(item, qty, pool="IMP", grade="NEW", rate=None):
    return {
        "item": str(item.pk),
        "pool": pool,
        "grade": grade,
        "qty": str(qty),
        "unit_rate": None if rate is None else str(rate),
    }


def put(who_, lines, key=CML):
    return send(who_, "put", f"/opening/{key}/lines/", {"lines": lines})


def feet_item(store):
    uom = UOM.objects.for_org(store.org).get(code="FT")
    kind = md.create_item_type(store.actor, store.org, {"code": f"R{uuid.uuid4().hex[:5]}", "name_en": "Rail type"})
    cat = md.create_category(
        store.actor, store.org, {"code": f"R{uuid.uuid4().hex[:5]}", "name_en": "Rails", "sku_prefix": "PR"}
    )
    return md.create_item(
        store.actor, store.org,
        {"name_en": f"Rail {uuid.uuid4().hex[:4]}", "name_bn": "রেল", "category": cat.pk, "item_type": kind.pk,
         "base_uom": uom.pk, "purchase_uom": uom.pk, "issue_uom": uom.pk},
    )  # fmt: skip


def run_chain(who, steps=("SSAE-CML", "AEN-CML")):
    for code in steps:
        res = send(who[code], "post", URL + "approve/")
        assert res.status_code == 200, (code, res.content)
    return send(who["SK-CML"], "get", URL).json()


# ---------------------------------------------------------------- the grid and the lines
def test_the_grid_lists_the_enabled_items_with_progress(org, who, store):
    other = feet_item(store)
    send(
        who["SK-CML"], "put", f"/items/{other.pk}/office-settings/", {"office": CML, "is_enabled": False}
    )  # no right: refused
    services.save_office_setting(store.actor, org, other.pk, store.office, {"is_enabled": False})
    grid = send(who["SK-CML"], "get", URL + "grid/").json()
    codes = [r["code"] for r in grid["results"]]
    assert store.item.code in codes and other.code not in codes
    assert grid["progress"] == {"filled": 0, "total": len(codes)}
    assert put(who["SK-CML"], [line(store.item, 5, rate="10")]).json() == {"saved": 1, "removed": 0}
    assert send(who["SK-CML"], "get", URL + "grid/").json()["progress"]["filled"] == 1
    assert send(who["SK-CML"], "get", URL + f"grid/?q={store.item.code}").json()["count"] == 1
    assert send(who["SK-CML"], "get", URL + "grid/?q=zzzz-none").json()["count"] == 0


def test_a_line_is_checked_and_nothing_is_saved_when_one_is_wrong(org, who, store):
    sk = who["SK-CML"]
    bad = [line(store.item, 5), line(store.item, "-1", "SAR")]
    res = put(sk, bad)
    assert res.status_code == 400
    assert send(sk, "get", URL).json()["lines"] == []
    assert put(sk, [line(store.item, "abc")]).status_code == 400
    assert put(sk, [line(store.item, 1, pool="ZZZ")]).status_code == 400
    assert put(sk, [line(store.item, 1, grade="XX")]).status_code == 400
    assert put(sk, [{**line(store.item, 1), "item": str(uuid.uuid4())}]).status_code == 400
    assert put(sk, [line(store.item, 1), line(store.item, 2)]).status_code == 400  # the same line twice


def test_only_the_allowed_pools_of_an_item_take_stock(org, who, store):
    services.save_profile(store.actor, org, store.item.pk, {}, [store.pool("IMP").pk])
    sk = who["SK-CML"]
    assert put(sk, [line(store.item, 3, "SAR")]).status_code == 400
    assert put(sk, [line(store.item, 3, "IMP")]).status_code == 200


@pytest.mark.setting("br.opening.rate_required")
def test_a_blank_or_zero_quantity_removes_the_line_and_rates_follow_the_setting(org, who, store):
    sk = who["SK-CML"]
    put(sk, [line(store.item, 4)])
    assert put(sk, [{**line(store.item, 0)}]).json() == {"saved": 0, "removed": 1}
    settings_services.set_value(None, "br.opening.rate_required", True, organization=org)
    from core.settings_registry import selectors

    selectors.bump_version()
    assert put(sk, [line(store.item, 4)]).status_code == 400
    assert put(sk, [line(store.item, 4, rate="-2")]).status_code == 400
    assert put(sk, [line(store.item, 4, rate="12.5")]).status_code == 200


def test_a_length_unit_takes_feet_and_inches(org, who, store):
    rail = feet_item(store)
    sk = who["SK-CML"]
    for typed, feet in (("712'-6\"", "712.500"), ("712.5", "712.500"), ("৭১২-৬", "712.500"), ('6"', "0.500")):
        assert put(sk, [line(rail, typed)]).status_code == 200, typed
        got = next(r for r in send(sk, "get", URL).json()["lines"] if r["item"] == str(rail.pk))
        assert got["qty"] == feet
    assert put(sk, [line(rail, "712'-13\"")]).status_code == 400  # twelve inches or more
    assert put(sk, [line(rail, "long")]).status_code == 400


# ---------------------------------------------------------------- the approval and the lock
def test_the_whole_flow_posts_one_opening_document_and_locks(org, who, store):
    sk = who["SK-CML"]
    rail = feet_item(store)
    put(
        sk,
        [
            line(store.item, 7, "IMP", "NEW", "100"),
            line(store.item, 2, "IMP", "SH"),
            line(store.item, 3, "SAR", "NEW"),
            line(rail, "10'-6\"", "PET"),
        ],
    )
    res = send(sk, "post", URL + "submit/")
    assert res.status_code == 200 and res.json()["status"] == "SUBMITTED"
    steps = res.json()["approval"]["steps"]
    assert [x["resolver"] for x in steps] == ["office_in_charge", "sub_division"] and all(
        x["approvers"] >= 1 for x in steps
    )
    mid = send(who["SSAE-CML"], "post", URL + "approve/").json()
    assert mid["status"] == "SUBMITTED" and mid["approval"]["current_step"] == 1
    done = send(who["AEN-CML"], "post", URL + "approve/").json()
    assert done["status"] == "LOCKED" and done["core_document_id"] and done["locked_at"]
    # the same quantities are on hand in core's ledger, by pool and grade
    wh = store.office.warehouse_id
    assert services.pool_balance(store.item.pk, store.pool("IMP").pk, wh) == Decimal("9")
    assert services.pool_balance(store.item.pk, store.pool("SAR").pk, wh) == Decimal("3")
    assert services.pool_balance(rail.pk, store.pool("PET").pk, wh) == Decimal("10.5")
    from apps.inventory.models import InventoryTransaction

    docs = InventoryTransaction.objects.filter(organization=org, warehouse_id=wh, txn_type="OPENING")
    assert docs.count() == 1 and str(docs.get().pk) == done["core_document_id"]
    assert docs.get().lines.count() == 4


def test_after_the_lock_every_change_is_a_409(org, who, store):
    sk = who["SK-CML"]
    put(sk, [line(store.item, 7)])
    send(sk, "post", URL + "submit/")
    assert put(sk, [line(store.item, 9)]).status_code == 409  # waiting for approval: not a draft
    run_chain(who)
    for res in (put(sk, [line(store.item, 9)]), send(sk, "post", URL + "submit/")):
        assert (res.status_code, error_code(res)) == (409, "session_locked")
    from django.core.files.uploadedfile import SimpleUploadedFile

    imp = sk.post(
        f"/api/v1/br{URL}import/",
        {"file": SimpleUploadedFile("o.xlsx", sheet([[store.item.code, "x", "IMP", "NEW", 1, "NOS", None]]))},
        format="multipart",
    )
    assert (imp.status_code, error_code(imp)) == (409, "session_locked")
    checked = sk.post(
        f"/api/v1/br{URL}import/?check=1",
        {"file": SimpleUploadedFile("o.xlsx", sheet([[store.item.code, "x", "IMP", "NEW", 1, "NOS", None]]))},
        format="multipart",
    )
    assert (checked.status_code, error_code(checked)) == (409, "session_locked")  # a check only is refused as well
    assert services.pool_balance(store.item.pk, store.pool("IMP").pk, store.office.warehouse_id) == Decimal("7")


def test_an_empty_draft_cannot_be_submitted_and_needs_the_right(org, who, store):
    assert send(who["SK-CML"], "post", URL + "submit/").status_code == 404  # no session yet
    put(who["SK-CML"], [line(store.item, 0)])
    assert send(who["SK-CML"], "post", URL + "submit/").status_code == 400
    assert send(who["AEN-CML"], "post", URL + "submit/").status_code == 403  # AEN approves, does not enter


def asked(store):
    return [step.resolver for step in rulebook.steps("opening", store.office)]


def test_without_incharge_approval_the_chain_starts_at_the_sub_division(org, who, store):
    settings_services.set_value(None, "br.enforce.incharge_opening", False, organization=org)
    from core.settings_registry import selectors

    selectors.bump_version()
    assert asked(store) == ["sub_division"]
    sk = who["SK-CML"]
    put(sk, [line(store.item, 4)])
    steps = send(sk, "post", URL + "submit/").json()["approval"]["steps"]
    assert [s["resolver"] for s in steps] == ["sub_division"]
    assert send(who["SSAE-CML"], "post", URL + "approve/").status_code in (403, 404)  # not an approver now
    assert send(who["AEN-CML"], "post", URL + "approve/").json()["status"] == "LOCKED"


def test_the_chain_follows_the_setting(org, store):
    settings_services.set_value(None, "br.chain.opening", "sub_division,division", organization=org)
    from core.settings_registry import selectors

    selectors.bump_version()
    # 4.1: with the store's In-Charge approval on (the default) the Store In-Charge is always the first step
    assert asked(store) == ["office_in_charge", "sub_division", "division"]
    settings_services.set_value(None, "br.enforce.incharge_opening", False, organization=org)
    selectors.bump_version()
    assert asked(store) == ["sub_division", "division"]


def test_a_chain_that_names_the_division_ends_with_the_den(org, who, store):
    """3.4 / D-BR-080: the DEN holds the right, for the stores of the own division only."""
    who |= {code: client_for(holder(org, code), org) for code in ("DEN1-CTG", "DEN2-CTG")}
    settings_services.set_value(None, "br.chain.opening", "sub_division,division", organization=org)
    put(who["SK-CML"], [line(store.item, 5, rate="10")])
    assert send(who["SK-CML"], "post", URL + "submit/").status_code == 200
    got = run_chain(who, ("SSAE-CML", "AEN-CML"))
    assert got["status"] != "LOCKED"  # the division is still to answer
    assert send(who["DEN2-CTG"], "post", URL + "approve/").status_code in (403, 404)
    assert run_chain(who, ("DEN1-CTG",))["status"] == "LOCKED"


def test_an_approver_sends_it_back_with_a_reason_and_it_can_be_sent_again(org, who, store):
    sk = who["SK-CML"]
    put(sk, [line(store.item, 4)])
    send(sk, "post", URL + "submit/")
    assert send(who["SSAE-CML"], "post", URL + "send-back/", {"comment": ""}).status_code == 400
    back = send(who["SSAE-CML"], "post", URL + "send-back/", {"comment": "Count the fish plates again"}).json()
    assert back["status"] == "DRAFT" and back["send_back_note"] == "Count the fish plates again"
    assert put(sk, [line(store.item, 5)]).status_code == 200
    assert send(sk, "post", URL + "submit/").json()["status"] == "SUBMITTED"
    assert run_chain(who)["status"] == "LOCKED"


def test_a_person_cannot_approve_what_they_entered(org, store):
    ssae = client_for(holder(org, "SSAE-CML", "SK-CML"), org)
    aen = client_for(holder(org, "AEN-CML"), org)
    put(ssae, [line(store.item, 4)])
    send(ssae, "post", URL + "submit/")
    res = send(ssae, "post", URL + "approve/")
    assert res.status_code in (403, 404, 422)
    # the In-Charge's own entry counts as the In-Charge step (D-BR-088), so the AEN is next
    assert send(aen, "post", URL + "approve/").status_code == 200


# ---------------------------------------------------------------- the scope
def test_a_store_sees_and_changes_only_its_own_opening_stock(org, who, store):
    lkm = "SSAE/WAY-LKM"
    assert send(who["SK-LKM"], "get", URL).status_code == 404
    assert put(who["SK-LKM"], [line(store.item, 1)], key=CML).status_code == 404
    assert send(who["SK-LKM"], "get", f"/opening/{lkm}/").status_code == 200
    listing = send(who["SK-CML"], "get", "/opening/").json()
    assert [r["office"] for r in listing] == [CML] and listing[0]["status"] == "NONE"
    assert [r["office"] for r in send(who["AEN-CML"], "get", "/opening/").json()] == [CML, lkm]
    assert send(who["SK-LKM"], "get", URL + "grid/").status_code == 404
    assert send(who["SK-LKM"], "get", URL + "template/").status_code == 404


def test_a_sub_division_office_has_no_store(org, admin):
    assert send(admin, "get", "/opening/SUBDIV-CML/").status_code == 404


# ---------------------------------------------------------------- Excel
def sheet(rows, head=services_opening.TEMPLATE_HEAD):
    book = Workbook()
    ws = book.active
    ws.append(list(head))
    for r in rows:
        ws.append(list(r))
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def upload(client, content, check=False):
    from django.core.files.uploadedfile import SimpleUploadedFile

    path = URL + "import/" + ("?check=1" if check else "")
    return client.post(f"/api/v1/br{path}", {"file": SimpleUploadedFile("o.xlsx", content)}, format="multipart")


def test_the_template_has_every_enabled_item_pool_and_grade(org, who, store):
    services.save_profile(store.actor, org, store.item.pk, {}, [store.pool("IMP").pk, store.pool("SAR").pk])
    res = who["SK-CML"].get(f"/api/v1/br{URL}template/")
    assert res.status_code == 200 and "opening-CML.xlsx" in res["Content-Disposition"]
    rows = list(load_workbook(io.BytesIO(res.content)).active.iter_rows(values_only=True))
    assert tuple(rows[0]) == services_opening.TEMPLATE_HEAD
    mine = [r for r in rows[1:] if r[0] == store.item.code]
    grades = {r[3] for r in mine}
    assert len(mine) == 2 * len(grades) and {"NEW", "SH", "US"} <= grades and {r[5] for r in mine} == {"NOS"}


def test_a_good_sheet_is_saved_and_a_bad_one_saves_nothing(org, who, store):
    sk = who["SK-CML"]
    code = store.item.code
    good = sheet(
        [
            [code, "x", "IMP", "NEW", 5, "NOS", 10],
            [code, "x", "IMP", "SH", 2, "NOS", None],
            [code, "x", "SAR", "NEW", None, "NOS", None],
        ]
    )
    res = upload(sk, good).json()
    assert res == {"rows": 3, "filled": 2, "errors": [], "saved": True}
    assert len(send(sk, "get", URL).json()["lines"]) == 2
    bad = sheet(
        [
            [code, "x", "IMP", "NEW", 9, "NOS", None],  # fine
            ["NO-SUCH", "x", "IMP", "NEW", 1, "NOS", None],
            [code, "x", "ZZZ", "NEW", 1, "NOS", None],
            [code, "x", "IMP", "US", "abc", "NOS", None],
            [code, "x", "IMP", "US", 1, "FT", None],
            [code, "x", "IMP", "SH", -1, "NOS", None],
            [code, "x", "PET", "NEW", 1, "NOS", None],
            [code, "x", "PET", "NEW", 1, "NOS", None],
        ]
    )
    report = upload(sk, bad).json()
    assert report["saved"] is False
    assert [(e["row"], e["code"]) for e in report["errors"]] == [
        (3, "no_item"),
        (4, "pool"),
        (5, "number"),
        (6, "unit"),
        (7, "negative"),
        (9, "duplicate"),
    ]
    assert all(e["message"] and e["message_bn"] for e in report["errors"])
    lines = send(sk, "get", URL).json()["lines"]
    assert sorted(Decimal(r["qty"]) for r in lines) == [Decimal("2"), Decimal("5")]  # untouched


def test_a_check_only_upload_saves_nothing_and_a_blank_cell_removes_a_line(org, who, store):
    sk = who["SK-CML"]
    code = store.item.code
    assert upload(sk, sheet([[code, "x", "IMP", "NEW", 5, "NOS", None]]), check=True).json()["saved"] is False
    assert send(sk, "get", URL).json()["lines"] == []
    upload(sk, sheet([[code, "x", "IMP", "NEW", 5, "NOS", None]]))
    assert upload(sk, sheet([[code, "x", "IMP", "NEW", None, "NOS", None]])).json()["saved"] is True
    assert send(sk, "get", URL).json()["lines"] == []


def test_a_wrong_file_is_refused(org, who, store):
    sk = who["SK-CML"]
    assert upload(sk, b"not excel").status_code == 400
    assert upload(sk, sheet([], head=("a", "b"))).status_code == 400
    assert sk.post(f"/api/v1/br{URL}import/", {}, format="multipart").status_code == 400
    assert upload(who["SK-LKM"], sheet([])).status_code == 404


# ---------------------------------------------------------------- the resolvers
@pytest.mark.setting("br.approver.subdiv")
def test_the_resolvers_name_the_posts_of_the_stores_offices(org, who, store):
    from apps.br_org import approvals
    from apps.workflow.registry import ResolveContext

    ctx = ResolveContext(org, "br_opening", None, store.office.warehouse_id, None, None)
    named = {r.code: set(r.resolve(ctx)) for r in approvals.RESOLVERS}
    from apps.br_items import services_opening as _s  # noqa: F401
    from core.rbac import selectors as rbac
    from core.rbac.models import Role

    ssae = set(rbac.user_ids_with_role(org, Role.objects.get(organization=org, code="SSAE-CML").pk))
    assert named["office_in_charge"] == ssae and ssae
    both = len(named["sub_division"])
    assert both >= 2  # AEN and SAEN of Cumilla
    settings_services.set_value(None, "br.approver.subdiv", "aen", organization=org)
    from core.settings_registry import selectors

    selectors.bump_version()
    assert 1 <= len(approvals.sub_division(ctx)) < both
    assert named["division"] == set(
        rbac.user_ids_with_role(org, Role.objects.get(organization=org, code="DEN1-CTG").pk)
    )
    assert approvals.ancestor(store.office, "ZONE") is not None and approvals.ancestor(None, "ZONE") is None
    unknown = ResolveContext(org, "br_opening", None, uuid.uuid4(), None, None)
    assert approvals.office_in_charge(unknown) == []


def test_the_session_is_one_per_office_and_audited(org, store):
    a = services_opening.start_session(store.actor, org, store.office)
    b = services_opening.start_session(store.actor, org, store.office)
    assert a.pk == b.pk and OpeningSession.objects.filter(office=store.office).count() == 1
    assert Office.objects.filter(organization=org, warehouse__isnull=True).exists()


def test_br_registers_its_four_resolvers(org, admin, who):
    """UPSTREAM-003: core's own test of this list is deselected here because BR registers real resolvers."""
    listed = admin.get("/api/v1/approval-workflows/resolvers/")
    assert listed.status_code == 200
    assert {"office_in_charge", "sub_division", "division", "zone"} <= {r["code"] for r in listed.json()}
    assert who["SK-CML"].get("/api/v1/approval-workflows/resolvers/").status_code == 403


def test_the_papers_of_an_opening_stock_follow_the_stores_warehouse(org, who, store):
    from core.files import owners

    session = services_opening.start_session(store.actor, org, store.office)
    kind = owners.get("br_items.openingsession")
    assert kind is not None and kind.view_permission is None
    record = kind.resolve(org, session.pk)
    assert record is not None and record.warehouse_id == store.office.warehouse_id
    assert record.org_unit_id == store.office.org_unit_id
    assert kind.resolve(org, uuid.uuid4()) is None
    assert kind.is_open is not None and kind.is_open(org, session.pk)
    OpeningSession.objects.filter(pk=session.pk).update(status="LOCKED")
    assert not kind.is_open(org, session.pk)  # no more papers after the lock


def test_a_blank_quantity_on_an_unknown_pool_or_grade_is_not_a_crash(org, who, store):
    sk = who["SK-CML"]
    blank = {**line(store.item, ""), "pool": "ZZZ", "grade": "QQQ"}
    assert put(sk, [blank]).status_code == 200
    res = upload(sk, sheet([[store.item.code, "x", None, None, None, "NOS", None]]))
    assert res.status_code == 200 and res.json()["errors"] == []


def test_a_huge_number_is_a_row_error_not_a_500(org, who, store):
    sk = who["SK-CML"]
    for qty, rate in (("1e30", None), ("999999999999", None), ("1", "1e30"), ("1", "9999999999999")):
        res = put(sk, [line(store.item, qty, rate=rate)])
        assert res.status_code == 400, (qty, rate)
        assert res.json()["error"]["details"][0]["code"] == "too_big"


def test_the_template_holds_exact_numbers_and_no_formula_from_a_name(org, who, store):
    sk = who["SK-CML"]
    assert put(sk, [line(store.item, "12.345", rate="7.5")]).status_code == 200
    from openpyxl import load_workbook

    book = load_workbook(io.BytesIO(send(sk, "get", URL + "template/").content))
    cells = [r for r in book.active.iter_rows(min_row=2, values_only=True) if r[0] == store.item.code and r[4]]
    assert cells and float(cells[0][4]) == 12.345 and not str(cells[0][1]).startswith(("=", "+", "-", "@"))


def test_opening_figures_are_for_those_who_enter_or_approve_them(org, who, store):
    # the CE has neither right; the DEN may approve (D-BR-080), so sees the stores of the own division and no other
    for code in ("CE-E", "DEN2-CTG"):
        other = client_for(holder(org, code), org)
        assert send(other, "get", URL).status_code == 404
        assert send(other, "get", URL + "grid/").status_code == 404
        assert CML not in [r["office"] for r in send(other, "get", "/opening/").json()]
    assert send(client_for(holder(org, "DEN1-CTG"), org), "get", URL).status_code == 200
    assert send(who["SK-CML"], "get", URL).status_code == 200


def test_the_audit_entry_of_a_save_keeps_each_line_before_and_after(org, who, store):
    from core.audit.models import AuditLog

    sk = who["SK-CML"]
    put(sk, [line(store.item, 5)])
    put(sk, [line(store.item, 8)])
    entry = found(AuditLog.objects.filter(action="br_items.opening.lines_saved").order_by("-id").first())
    changes = entry.changes["after"]["changes"]
    assert changes[0]["before"]["qty"].startswith("5") and changes[0]["after"]["qty"].startswith("8")


def test_the_opening_posts_to_the_receiving_place_where_requisitions_can_take_it(org, who, store):
    """Chrome walk 6: it went to the oldest place, which can be DISPATCH; a requisition then said "0 in stock"."""
    from datetime import timedelta

    from apps.inventory.models import InventoryBalance
    from apps.warehouses.models import Location

    places = Location.objects.filter(warehouse_id=store.office.warehouse_id)
    oldest = found(places.order_by("created_at").first())
    places.filter(system_type="DISPATCH").update(created_at=oldest.created_at - timedelta(days=1))
    put(who["SK-CML"], [line(store.item, 7, "IMP", "NEW", "100")])
    send(who["SK-CML"], "post", URL + "submit/")
    send(who["SSAE-CML"], "post", URL + "approve/")
    send(who["AEN-CML"], "post", URL + "approve/")
    held = InventoryBalance.objects.filter(warehouse_id=store.office.warehouse_id, item=store.item, on_hand__gt=0)
    assert [b.location.system_type for b in held] == ["RECEIVING"]


@pytest.mark.setting("br.opening.location")
def test_the_opening_posts_to_the_location_named_in_the_setting(org, who, store):
    from apps.inventory.models import InventoryBalance
    from apps.warehouses.models import Location
    from core.settings_registry import services as settings_services

    first = (
        Location.objects.filter(warehouse_id=store.office.warehouse_id, is_active=True).order_by("created_at").first()
    )
    other = Location.objects.create(
        organization=org, warehouse=store.office.warehouse, code="X9", full_code="X9", name_en="Second", is_active=True
    )
    settings_services.set_value(None, "br.opening.location", "X9", organization=org)
    put(who["SK-CML"], [line(store.item, 7, "IMP", "NEW", "100")])
    send(who["SK-CML"], "post", URL + "submit/")
    send(who["SSAE-CML"], "post", URL + "approve/")
    send(who["AEN-CML"], "post", URL + "approve/")
    held = InventoryBalance.objects.filter(warehouse_id=store.office.warehouse_id, item=store.item, on_hand__gt=0)
    assert {b.location_id for b in held} == {other.pk} and found(first).pk != other.pk


def test_cores_default_category_and_grade_are_not_offered(org, who, store):
    """Chrome walk 6: the opening page listed GENERAL, which is no BR category."""
    sk = who["SK-CML"]
    grid = send(sk, "get", URL + "grid/?office=SSAE/WAY-CML").json()
    assert "GENERAL" not in {p for r in grid["results"] for p in r["pools"]}
    book = load_workbook(io.BytesIO(send(sk, "get", URL + "template/").content))
    rows = list(book.active.iter_rows(min_row=2, values_only=True))
    assert rows and not {r[2] for r in rows} & {"GENERAL"} and not {r[3] for r in rows} & {"STANDARD"}
