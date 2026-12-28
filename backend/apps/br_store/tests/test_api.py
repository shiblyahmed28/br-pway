"""4.1: the store settings API: defaults, office overrides, limits (with copy), chains, the AEN/SAEN approver, work
types; the scope (404 outside an office's reach, organization-wide changes need an organization-wide role); the audit
entries with old and new values; the seeds."""

from __future__ import annotations

import pytest

from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import as_, error_code, manager_of, send
from apps.br_org.tests.test_scope import holder
from apps.br_store.models import IssueLimit, WorkType
from core.audit.models import AuditLog
from core.settings_registry.models import SettingChange

pytestmark = pytest.mark.django_db

CML, LKM = "SSAE/WAY-CML", "SSAE/WAY-LKM"
BASE = "/store-settings/"
WHY = {"reason": "BR asked for it"}


@pytest.fixture
def store(org):
    return build_store(org)


def audited(action):
    return list(AuditLog.objects.filter(action=action).order_by("at"))


def test_the_overview_has_every_section(org, admin, store):
    data = send(admin, "get", BASE).json()
    assert data["enforcement"]["defaults"]["incharge"]["direct_out"]["on"] is True
    assert data["enforcement"]["defaults"]["incharge"]["return"]["on"] is False
    assert data["enforcement"]["defaults"]["inspection_min_value"] == 500000
    assert {c["doc_type"] for c in data["chains"]} == {
        "stock_in", "opening", "damage", "pool_move", "audit_adj", "over_limit", "reversal",
    }  # fmt: skip
    assert data["approver_subdiv"] == "either" and CML in [o["key"] for o in data["offices"]]
    assert {p["code"] for p in data["pools"]} >= {"IMP", "SAR", "CON", "PET", "RLF"}


def test_defaults_are_saved_and_audited_with_old_and_new_values(org, admin, store):
    res = send(
        admin,
        "put",
        BASE + "defaults/",
        {
            **WHY,
            "incharge": {"direct_out": False, "return": True},
            "inspection_transfer": True,
            "inspection_min_value": 0,
        },
    )
    assert res.status_code == 200
    body = send(admin, "get", BASE).json()["enforcement"]["defaults"]
    assert body["incharge"]["direct_out"]["on"] is False and body["incharge"]["return"]["on"] is True
    assert body["inspection_transfer"] is True and body["inspection_min_value"] == 0
    changes = [e.changes for e in audited("settings.value.changed")]  # the key itself is masked in the audit log
    assert {"key": "***", "level": "ORGANIZATION", "before": None, "after": False, **WHY} in changes
    assert {
        "key": "***",
        "level": "ORGANIZATION",
        "before": None,
        "after": True,
        **WHY,
    } in changes  # return switched on
    assert send(admin, "put", BASE + "defaults/", {**WHY, "incharge": {"nonsense": True}}).status_code == 400
    assert send(admin, "put", BASE + "defaults/", {**WHY, "inspection_min_value": -1}).status_code == 400


def test_an_override_is_saved_listed_audited_and_removed(org, admin, store):
    put = {"office": CML, "txn_type": "direct_out", "incharge_required": False, "reason": "one person"}
    assert send(admin, "put", BASE + "overrides/", put).status_code == 200
    listed = send(admin, "get", BASE).json()["enforcement"]["overrides"]
    assert listed == [
        {
            "office": CML,
            "txn_type": "direct_out",
            "incharge_required": False,
            "inspection_required": None,
            "reason": "one person",
        }
    ]
    send(admin, "put", BASE + "overrides/", {**put, "incharge_required": True, "reason": "two again"})
    send(
        admin, "put", BASE + "overrides/", {**WHY, "office": CML, "txn_type": "direct_out"}
    )  # both null: the general rule
    assert send(admin, "get", BASE).json()["enforcement"]["overrides"] == []
    kept = SettingChange.objects.filter(key="br.enforce.incharge_direct_out").order_by("created_at", "id")
    assert [(c.old_value, c.new_value, c.reason) for c in kept] == [
        (None, False, "one person"), (False, True, "two again"), (True, None, WHY["reason"]),
    ]  # fmt: skip


def test_every_change_of_a_rule_needs_a_reason(org, admin, store):
    for path, body in (
        ("defaults/", {"inspection_transfer": True}),
        ("overrides/", {"office": CML, "txn_type": "direct_out", "incharge_required": False}),
        ("chains/", {"doc_type": "damage", "chain": ["division"]}),
        ("approver/", {"mode": "aen"}),
    ):
        res = send(admin, "put", BASE + path, body)
        assert res.status_code == 400 and res.json()["error"]["details"][0]["field"] == "reason", path
        assert send(admin, "put", BASE + path, {**body, **WHY}).status_code == 200, path


def test_an_override_checks_the_type_and_the_kind_of_answer(org, admin, store):
    bad = [
        {**WHY, "office": CML, "txn_type": "nonsense", "incharge_required": True},
        {**WHY, "office": CML, "txn_type": "transfer_receive", "incharge_required": True},
        {**WHY, "office": CML, "txn_type": "direct_out", "inspection_required": True},
    ]
    assert [send(admin, "put", BASE + "overrides/", b).status_code for b in bad] == [400, 400, 400]
    ok = {**WHY, "office": CML, "txn_type": "transfer_receive", "inspection_required": True}
    assert send(admin, "put", BASE + "overrides/", ok).status_code == 200


def test_limits_are_added_changed_listed_and_removed(org, admin, store):
    tiers = [{"over_factor": "1", "resolver": "sub_division"}, {"over_factor": "3", "resolver": "division"}]
    made = send(
        admin,
        "post",
        BASE + "limits/",
        {"office": CML, "item": str(store.item.pk), "per_issue_qty": "500", "per_month_qty": "4000", "tiers": tiers},
    )
    assert made.status_code == 201, made.content
    row = made.json()
    assert (
        row["item_code"] == store.item.code
        and row["per_issue_qty"] == "500.000"
        and [t["resolver"] for t in row["tiers"]] == ["sub_division", "division"]
    )
    assert send(admin, "get", BASE + f"limits/?office={CML}").json()[0]["id"] == row["id"]
    patched = send(admin, "patch", BASE + f"limits/{row['id']}/", {"per_issue_qty": "600"})
    assert (
        patched.status_code == 200
        and patched.json()["per_issue_qty"] == "600.000"
        and patched.json()["per_month_qty"] == "4000.000"
    )
    entry = audited("br_store.limit.saved")[-1]
    assert (entry.changes["before"]["per_issue_qty"], entry.changes["after"]["per_issue_qty"]) == ("500.000", "600.000")
    assert send(admin, "delete", BASE + f"limits/{row['id']}/").status_code == 204
    assert send(admin, "get", BASE + f"limits/?office={CML}").json() == []
    assert IssueLimit.objects.filter(is_active=False).count() == 1 and len(audited("br_store.limit.removed")) == 1
    assert send(admin, "delete", BASE + f"limits/{row['id']}/").status_code == 404


def test_a_limit_is_checked(org, admin, store):
    pool = send(admin, "get", BASE).json()["pools"][0]["id"]
    item = str(store.item.pk)
    for body in (
        {"office": CML, "per_issue_qty": "1"},  # neither item nor pool
        {"office": CML, "item": item, "pool": pool, "per_issue_qty": "1"},  # both
        {"office": CML, "item": item},  # no measure
        {"office": CML, "item": item, "per_issue_qty": "-1"},
        {"office": CML, "item": item, "per_issue_qty": "abc"},
        {"office": CML, "item": item, "per_issue_qty": "1e30"},
        {"office": CML, "item": item, "per_month_value": "9999999999999"},
        {"office": CML, "item": item, "per_issue_qty": "1", "tiers": [{"over_factor": "1", "resolver": "boss"}]},
        {"office": CML, "item": item, "per_issue_qty": "1", "tiers": [{"over_factor": "0.5", "resolver": "division"}]},
        {
            "office": CML,
            "item": item,
            "per_issue_qty": "1",
            "tiers": [{"over_factor": "3", "resolver": "division"}, {"over_factor": "1", "resolver": "sub_division"}],
        },
    ):
        assert send(admin, "post", BASE + "limits/", body).status_code == 400, body
    assert (
        send(
            admin,
            "post",
            BASE + "limits/",
            {"office": CML, "item": "00000000-0000-0000-0000-000000000000", "per_issue_qty": "1"},
        ).status_code
        == 404
    )
    first = send(admin, "post", BASE + "limits/", {"office": CML, "item": item, "per_issue_qty": "1"})
    assert first.status_code == 201
    again = send(admin, "post", BASE + "limits/", {"office": CML, "item": item, "per_issue_qty": "2"})
    assert again.status_code == 400 and again.json()["error"]["details"][0]["code"] == "limit_exists"
    assert (
        send(admin, "post", BASE + "limits/", {"office": CML, "pool": pool, "per_month_value": "5000"}).status_code
        == 201
    )


def test_limits_are_copied_to_other_stores_and_existing_ones_are_kept_unless_replaced(org, admin, store):
    item = str(store.item.pk)
    send(
        admin, "post", BASE + "limits/", {"office": CML, "item": item, "per_issue_qty": "500", "per_month_qty": "4000"}
    )
    copy = {"from_office": CML, "to_offices": [LKM]}
    assert send(admin, "post", BASE + "limits/copy/", copy).json() == {"created": 1, "replaced": 0, "skipped": 0}
    assert send(admin, "get", BASE + f"limits/?office={LKM}").json()[0]["per_issue_qty"] == "500.000"
    mine = send(admin, "get", BASE + f"limits/?office={CML}").json()[0]
    send(admin, "patch", BASE + f"limits/{mine['id']}/", {"per_issue_qty": "800"})
    assert send(admin, "post", BASE + "limits/copy/", copy).json() == {"created": 0, "replaced": 0, "skipped": 1}
    assert send(admin, "post", BASE + "limits/copy/", {**copy, "replace": True}).json() == {
        "created": 0,
        "replaced": 1,
        "skipped": 0,
    }
    assert send(admin, "get", BASE + f"limits/?office={LKM}").json()[0]["per_issue_qty"] == "800.000"
    assert (
        send(admin, "post", BASE + "limits/copy/", {"from_office": CML, "to_offices": ["NO-SUCH"]}).status_code == 404
    )


def test_a_chain_is_saved_with_known_steps_only(org, admin, store):
    ok = send(
        admin,
        "put",
        BASE + "chains/",
        {**WHY, "doc_type": "damage", "chain": ["office_in_charge", "sub_division", "division"]},
    )
    assert ok.status_code == 200 and {c["doc_type"]: c["chain"] for c in ok.json()}["damage"] == [
        "office_in_charge",
        "sub_division",
        "division",
    ]
    assert audited("settings.value.changed")[-1].changes["after"] == "office_in_charge,sub_division,division"
    for body in (
        {**WHY, "doc_type": "damage", "chain": ["boss"]},
        {**WHY, "doc_type": "damage", "chain": ["division", "division"]},
        {**WHY, "doc_type": "damage", "chain": []},
    ):
        assert send(admin, "put", BASE + "chains/", body).status_code == 400, body
    assert (
        send(admin, "put", BASE + "chains/", {**WHY, "doc_type": "nonsense", "chain": ["division"]}).status_code == 404
    )
    assert (
        send(admin, "put", BASE + "chains/", {**WHY, "doc_type": "over_limit", "chain": []}).status_code == 200
    )  # empty: the tiers decide


def test_the_subdivision_approver_is_aen_saen_or_either(org, admin, store):
    for mode in ("aen", "saen", "either"):
        assert send(admin, "put", BASE + "approver/", {**WHY, "mode": mode}).json() == {"approver_subdiv": mode}
    assert send(admin, "put", BASE + "approver/", {"mode": "both"}).status_code == 400


def test_the_chain_resolver_names_one_or_either_of_the_two_posts(org, admin, store):
    """`sub_division` follows the setting: AEN only, SAEN only, or any of the two (D-BR-012)."""
    from apps.br_org import approvals
    from apps.workflow.registry import ResolveContext

    holder(org, "AEN-CML")
    holder(org, "SAEN-CML")
    ctx = ResolveContext(org, "br_opening", None, store.office.warehouse_id, None, None)
    sizes = {}
    for mode in ("aen", "saen", "either"):
        send(admin, "put", BASE + "approver/", {**WHY, "mode": mode})
        sizes[mode] = set(approvals.sub_division(ctx))
    assert sizes["aen"] and sizes["saen"] and not sizes["aen"] & sizes["saen"]
    assert sizes["either"] == sizes["aen"] | sizes["saen"]


def test_work_types_are_added_changed_and_switched_off(org, admin, store):
    made = send(
        admin,
        "post",
        BASE + "work-types/",
        {"code": "culvert", "name_bn": "কালভার্ট মেরামত", "name_en": "Culvert repair", "sort": 9},
    )
    assert made.status_code == 201 and made.json()["code"] == "CULVERT"
    wid = made.json()["id"]
    assert (
        send(admin, "post", BASE + "work-types/", {"code": "CULVERT", "name_bn": "x"}).json()["error"]["details"][0][
            "code"
        ]
        == "code_exists"
    )
    assert send(admin, "post", BASE + "work-types/", {"code": "bad code!", "name_bn": "x"}).status_code == 400
    assert send(admin, "post", BASE + "work-types/", {"code": "NONAME"}).status_code == 400
    off = send(admin, "patch", BASE + f"work-types/{wid}/", {"is_active": False, "name_en": "Culvert"})
    assert off.status_code == 200 and off.json()["is_active"] is False and off.json()["code"] == "CULVERT"
    assert WorkType.objects.filter(code="CULVERT").count() == 1  # kept, not deleted
    assert (lambda c: (c["before"]["active"], c["after"]["active"]))(
        audited("br_store.work_type.saved")[-1].changes
    ) == (True, False)
    assert [w["code"] for w in send(admin, "get", BASE + "work-types/").json()][-1] == "CULVERT"


# ---------------------------------------------------------------- scope and rights
def test_people_without_the_right_get_403(org, store):
    sk = as_(org, "SK-CML")
    for method, path in (
        ("get", BASE),
        ("put", BASE + "defaults/"),
        ("get", BASE + f"limits/?office={CML}"),
        ("put", BASE + "chains/"),
    ):
        assert send(sk, method, path).status_code == 403, path


def test_a_right_that_covers_some_offices_only_is_refused(org, admin, store):
    """docs/WORKFLOW.md: only the Admin changes settings. Until 11.3 a DEN could for the own stores."""
    item = str(store.item.pk)
    made = send(admin, "post", BASE + "limits/", {"office": LKM, "item": item, "per_issue_qty": "5"}).json()
    narrow = manager_of(org, LKM, "br.settings.manage")  # the Laksam store only
    for method, path, body in (
        ("get", "", {}),
        ("get", f"limits/?office={LKM}", {}),
        ("post", "limits/", {"office": LKM, "item": item, "per_issue_qty": "1"}),
        ("patch", f"limits/{made['id']}/", {"per_issue_qty": "9"}),
        ("delete", f"limits/{made['id']}/", {}),
        ("post", "limits/copy/", {"from_office": LKM, "to_offices": [CML]}),
        ("put", "overrides/", {**WHY, "office": LKM, "txn_type": "opening", "incharge_required": False}),
        ("put", "defaults/", {**WHY, "inspection_transfer": True}),
        ("put", "chains/", {**WHY, "doc_type": "damage", "chain": ["division"]}),
        ("put", "approver/", {**WHY, "mode": "aen"}),
        ("get", "work-types/", {}),
        ("post", "work-types/", {"code": "X", "name_bn": "x"}),
    ):
        res = send(narrow, method, BASE + path, body)
        assert res.status_code == 403 and error_code(res) == "scope_too_narrow", path
    assert IssueLimit.objects.get(pk=made["id"]).per_issue_qty == 5


# ---------------------------------------------------------------- seeds
def test_the_seed_makes_the_work_types_and_the_cumilla_limit_once(org, store):
    from apps.br_org.seeding import SeedContext
    from apps.br_store import seeds

    ctx = SeedContext("work_types")
    WorkType.objects.all().delete()  # the fixture's organogram seed made them already
    seeds.seed_work_types(ctx)
    seeds.seed_work_types(ctx)  # again: nothing new
    assert WorkType.objects.count() == 6 and ctx.result.created == 6 and ctx.result.existing == 6
    assert {w.name_bn for w in WorkType.objects.all()} >= {
        "অকেজো বদলী",
        "মিসিং পূরণ",
        "জরুরি মেরামত",
        "দাপ্তরিক ব্যবহার",
    }
    from apps.masterdata import services as md

    kind = md.create_item_type(store.actor, org, {"code": "TERC", "name_en": "T"})
    cat = md.create_category(store.actor, org, {"code": "CERC", "name_en": "C", "sku_prefix": "PW"})
    erc = md.create_item(
        store.actor,
        org,
        {
            "name_en": "ERC",
            "name_bn": seeds.ERC_NAME,
            "category": cat.pk,
            "item_type": kind.pk,
            "base_uom": store.uom.pk,
            "purchase_uom": store.uom.pk,
            "issue_uom": store.uom.pk,
        },
    )
    seeds.seed_cumilla_limit(ctx)
    seeds.seed_cumilla_limit(ctx)
    row = IssueLimit.objects.get(item=erc)
    assert (row.office.key, row.per_issue_qty, row.per_month_qty) == (CML, 500, 4000)
    assert [(t["over_factor"], t["resolver"]) for t in row.tiers] == [("1", "sub_division"), ("3", "division")]
    assert IssueLimit.objects.filter(item=erc).count() == 1
