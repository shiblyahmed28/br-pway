"""4.4: stock in. One test group per variant, the rate setting, papers, the Store In-Charge step, recovered material and
its badge, the daily reminder, the scope."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal as D

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.br_comms.models import Delivery
from apps.br_items.tests.world import build_store
from apps.br_org.tests.found import found
from apps.br_org.tests.test_api import error_code, send
from apps.br_org.tests.test_scope import holder
from apps.br_store import hooks, services_in
from apps.br_store.models import BrIssueInfo, BrReceiptInfo, RecoveryLink, SourceBatch
from apps.br_store.tests.test_direct_out import CML, World
from apps.br_store.tests.test_direct_out import URL as OUT
from apps.inventory.models import InventoryBalance
from apps.workflow.models import ApprovalInstance, InstanceStatus
from apps.workflow.services import engine
from core.common.digits import bangla_digits
from core.common.exceptions import ValidationFailed
from core.files import services as file_services
from core.organizations.tests.fixtures import client_for

pytestmark = pytest.mark.django_db

IN = "/stock-in/"
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@pytest.fixture
def w(org):
    world = World(org, build_store(org))
    from apps.br_store import services

    for txn in ("direct_in", "in_against_pr", "in_project", "in_contract", "in_section_rehab", "in_recovered"):
        services.save_override(world.admin, org, world.store.office, txn, incharge=False, inspection=None)
    return world


def body(w, kind="DIRECT", qty="10", rate="25", pool="IMP", grade="NEW", header=None, extra=()):
    return {
        "office": CML, "kind": kind,
        "header": {
            "received_on": "2026-12-17", "late_reason": "Papers came later", "from_whom": "Supplier",
            "voucher_no": "V-1", **(header or {}),
        },
        "lines": [{"item": str(w.store.item.pk), "pool": pool, "grade": grade, "qty": qty, "rate": rate}, *extra],
    }  # fmt: skip


def make(w, *, paper=True, **kw):
    res = send(w.sk, "post", IN, body(w, **kw))
    assert res.status_code == 201, res.json()
    if paper:
        papers(w, res.json()["id"])
    return res.json()


def go(w, pk, step):
    return send(w.sk, "post", f"{IN}{pk}/{step}/")


def post(w, pk):
    """Sent by the keeper and approved by the AEN: every stock in has that step (docs/WORKFLOW.md)."""
    sent = go(w, pk, "submit")
    assert sent.status_code == 200 and sent.json()["stage"] == "WAITING_INCHARGE", sent.json()
    w.approve(pk, w.aen)
    return send(w.sk, "get", f"{IN}{pk}/").json()


def papers(w, pk):
    file_services.upload(
        w.admin,
        w.org,
        services_in.OWNER_TYPE,
        __import__("uuid").UUID(pk),
        SimpleUploadedFile("c.pdf", PDF, content_type="application/pdf"),
    )


def on_hand(w, pool="IMP", grade="NEW"):
    rows = InventoryBalance.objects.filter(
        warehouse=w.store.office.warehouse, item=w.store.item, pool__code=pool, grade__code=grade
    )
    return sum((r.on_hand for r in rows), D(0))


# ---------------------------------------------------------------- direct
def test_the_stock_in_screen_lists_the_stores_the_caller_may_receive_into(org, w):
    res = send(w.sk, "get", "/stock-in/stores/")
    assert res.status_code == 200 and [x["key"] for x in res.json()] == [CML]
    outsider = client_for(holder(org, "REQ-CML"), org)
    assert send(outsider, "get", "/stock-in/stores/").status_code == 403


def test_a_direct_receipt_posts_with_its_value(org, w):
    doc = make(w)
    assert doc["stage"] == "DRAFT" and float(doc["total"]) == 250 and on_hand(w) == 0
    done = post(w, doc["id"])
    assert done["stage"] == "POSTED" and done["number"]
    assert on_hand(w) == D(10)
    assert [t["action"] for t in done["timeline"]] == ["created", "submitted", "approved", "posted"]


@pytest.mark.setting("br.stock_in.rate_required")
def test_the_rate_is_required_when_the_setting_is_on_and_may_be_blank_when_off(org, w):
    res = send(w.sk, "post", IN, body(w, rate=""))
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "rate_required"
    w.set("br.stock_in.rate_required", False)
    assert send(w.sk, "post", IN, body(w, rate="")).status_code == 201
    assert send(w.sk, "post", IN, body(w, rate="-5")).status_code == 400


def test_a_draft_can_be_changed_and_cancelled(org, w):
    doc = make(w)
    changed = send(
        w.sk,
        "patch",
        f"{IN}{doc['id']}/",
        {"lines": [{"item": str(w.store.item.pk), "pool": "IMP", "grade": "NEW", "qty": "40", "rate": "10"}]},
    )
    assert changed.status_code == 200 and float(changed.json()["total"]) == 400
    assert go(w, doc["id"], "cancel").json()["stage"] == "CANCELLED"
    assert go(w, doc["id"], "submit").status_code == 409
    assert on_hand(w) == 0


def test_a_wrong_line_names_its_row(org, w):
    res = send(w.sk, "post", IN, body(w, qty="0"))
    assert res.status_code == 400 and res.json()["error"]["details"][0]["field"] == "lines[1].qty"
    assert send(w.sk, "post", IN, {**body(w), "kind": "NOPE"}).status_code == 400


# ---------------------------------------------------------------- against a purchase requisition
def test_against_pr_needs_the_number_and_the_papers_and_calls_the_hook(org, w):
    seen = []
    saved = (list(hooks._receipt_hooks), list(hooks._receipt_checks))  # the purchase module's own hook and check
    hooks._receipt_hooks.clear()
    hooks._receipt_checks.clear()
    hooks.register_receipt_hook(lambda info, lines: seen.append((info.pr_ref, lines)))
    try:
        assert send(w.sk, "post", IN, body(w, kind="AGAINST_PR")).status_code == 400
        doc = make(w, paper=False, kind="AGAINST_PR", header={"pr_ref": "PR/2026/0004"})
        refused = go(w, doc["id"], "submit")
        assert refused.status_code == 400 and refused.json()["error"]["details"][0]["code"] == "papers_required"
        papers(w, doc["id"])
        assert post(w, doc["id"])["stage"] == "POSTED"
        assert seen[0][0] == "PR/2026/0004" and seen[0][1][0]["qty"] == D(10)
    finally:
        hooks._receipt_hooks[:] = saved[0]
        hooks._receipt_checks[:] = saved[1]


# ---------------------------------------------------------------- project, contract, section
@pytest.mark.parametrize("kind", ["PROJECT", "CONTRACT", "SECTION_REHAB"])
def test_a_sourced_receipt_goes_to_sar_with_its_source_batch(org, w, kind):
    src = {"source": {"title_bn": "ডুয়েল গেজ প্রকল্প", "reference_no": "C-32", "date": "2026-12-01"}}
    assert (
        send(w.sk, "post", IN, body(w, kind=kind, pool="IMP", header=src)).json()["error"]["details"][0]["code"]
        == "pool_must_be_sar"
    )
    assert send(w.sk, "post", IN, body(w, kind=kind, pool="SAR", header={})).status_code == 400  # no source
    doc = make(w, paper=False, kind=kind, pool="SAR", header=src)  # the pool also defaults to SAR when left out
    assert doc["source"]["title_bn"] == "ডুয়েল গেজ প্রকল্প" and doc["lines"][0]["pool"] == "SAR"
    assert go(w, doc["id"], "submit").status_code == 400  # papers
    papers(w, doc["id"])
    assert post(w, doc["id"])["stage"] == "POSTED" and on_hand(w, "SAR") == D(10)
    batch = SourceBatch.objects.get(title_bn="ডুয়েল গেজ প্রকল্প")
    again = make(w, kind=kind, pool="SAR", header={"source": {"id": str(batch.pk)}})
    assert again["source"]["id"] == str(batch.pk) and SourceBatch.objects.count() == 1


def test_a_source_of_another_store_is_not_found(org, w):
    other = build_store(org, key="SSAE/WAY-LKM", name="Other")
    batch = SourceBatch.objects.create(organization=org, office=other.office, kind="PROJECT", title_bn="অন্য")
    res = send(w.sk, "post", IN, body(w, kind="PROJECT", pool="SAR", header={"source": {"id": str(batch.pk)}}))
    assert res.status_code == 400 and res.json()["error"]["details"][0]["field"] == "source.id"


# ---------------------------------------------------------------- recovered material and the badge
def _issue_expecting(w, expected="285"):
    w.stock(1000)
    request = w.body(350)
    request["work"].update({"expects_recovery": True, "expected_recovery_qty": expected})
    made = send(w.sk, "post", OUT, request).json()
    send(w.sk, "post", f"{OUT}{made['id']}/submit/")
    w.set("br.otp.direct_out_enabled", False)
    assert send(w.sk, "post", f"{OUT}{made['id']}/confirm/").json()["stage"] == "POSTED"
    return made["id"]


def recovered(w, issue, qty, grade="US"):
    return make(w, kind="RECOVERED", qty=str(qty), rate="0", pool="SAR", grade=grade, header={"issue": issue})


def badge(w, issue):
    return send(w.sk, "get", f"{OUT}{issue}/").json()["recovery"]


def test_recovering_285_against_the_demo_issue_clears_the_badge(org, w):
    issue = _issue_expecting(w)
    assert badge(w, issue)["due"] is True
    lookup = send(w.sk, "get", IN + f"lookup/?office={CML}").json()
    assert [i["id"] for i in lookup["issues"]] == [issue]
    doc = recovered(w, issue, 285)
    assert doc["issue"]["id"] == issue
    assert post(w, doc["id"])["stage"] == "POSTED"
    state = badge(w, issue)
    assert float(state["received"]) == 285 and state["due"] is False and state["closed"] is True
    assert RecoveryLink.objects.get().qty == D(285)
    assert on_hand(w, "SAR", "US") == D(285)
    assert send(w.sk, "get", IN + f"lookup/?office={CML}").json()["issues"] == []


def test_the_incharge_sees_the_challan_and_the_value_of_a_recovered_receipt(org, w):
    from apps.br_store.selectors_waiting import _receipt

    issue = _issue_expecting(w)
    doc = make(w, kind="RECOVERED", qty="60", rate="2.5", pool="SAR", grade="SH", header={"issue": issue})
    facts, _ = found(_receipt(org, doc["id"]))
    said = {f["key"]: f for f in facts}
    assert said["challan"]["value_en"] == send(w.sk, "get", f"{OUT}{issue}/").json()["challan_no"] != ""
    assert said["value"]["value_en"] == "৳150.00" and said["value"]["value_bn"] == "৳১৫০.০০"


def test_a_part_recovery_leaves_the_badge_until_the_total_is_reached(org, w):
    issue = _issue_expecting(w)
    post(w, recovered(w, issue, 100)["id"])
    assert badge(w, issue)["due"] is True
    post(w, recovered(w, issue, 185, grade="SH")["id"])
    assert badge(w, issue)["due"] is False


def test_a_draft_recovery_does_not_count(org, w):
    issue = _issue_expecting(w)
    recovered(w, issue, 285)
    assert badge(w, issue)["due"] is True


def test_recovered_material_is_used_grade_and_needs_a_posted_issue_of_the_store(org, w):
    issue = _issue_expecting(w)
    bad = send(w.sk, "post", IN, body(w, kind="RECOVERED", pool="SAR", grade="NEW", header={"issue": issue}))
    assert bad.json()["error"]["details"][0]["code"] == "grade_must_be_used"
    draft = send(w.sk, "post", OUT, w.body(5)).json()["id"]  # not posted
    res = send(w.sk, "post", IN, body(w, kind="RECOVERED", pool="SAR", grade="US", header={"issue": draft}))
    assert res.status_code == 400 and res.json()["error"]["details"][0]["field"] == "issue"


def test_the_incharge_can_close_the_badge_and_only_once(org, w):
    issue = _issue_expecting(w)
    boss = client_for(w.incharge, org)
    assert send(w.sk, "post", f"{OUT}{issue}/close-recovery/", {"reason": "lost"}).status_code == 403
    assert send(boss, "post", f"{OUT}{issue}/close-recovery/", {"reason": " "}).status_code == 400  # say why
    done = send(boss, "post", f"{OUT}{issue}/close-recovery/", {"reason": "lost"})
    assert done.status_code == 200 and done.json()["recovery"]["due"] is False
    assert send(boss, "post", f"{OUT}{issue}/close-recovery/", {}).status_code == 409
    assert BrIssueInfo.objects.get(document_id=issue).recovery_closed_by is not None


def test_an_issue_that_expects_nothing_cannot_be_closed(org, w):
    w.stock(100)
    made = send(w.sk, "post", OUT, w.body(5)).json()["id"]
    boss = client_for(w.incharge, org)
    assert send(boss, "post", f"{OUT}{made}/close-recovery/", {}).status_code == 409


def test_the_open_quantity_is_what_neither_came_back_unused_nor_as_old_material(org, w):
    """13.7: 350 given, 285 old pieces expected. 50 came back unused, 100 as S/H, 35 as U/S."""
    issue = _issue_expecting(w)
    back = send(w.sk, "post", f"{OUT}{issue}/return/", {"item": str(w.store.item.pk), "qty": "50"}).json()
    assert float(badge(w, issue)["unused"]) == 0  # the In-Charge has not agreed yet
    w.approve(back["id"], w.incharge)
    post(w, recovered(w, issue, 100, grade="SH")["id"])
    post(w, recovered(w, issue, 35)["id"])
    row = send(w.sk, "get", IN + f"lookup/?office={CML}").json()["issues"][0]
    assert [float(row[k]) for k in ("issued", "expected", "unused", "sh", "us", "open")] == [350, 285, 50, 100, 35, 100]
    assert row["lines"][0]["item_code"] == w.store.item.code


def test_without_a_number_as_much_old_as_new_is_expected(org, w):
    issue = _issue_expecting(w, expected="")
    assert badge(w, issue)["expected"] is None and float(badge(w, issue)["open"]) == 350
    post(w, recovered(w, issue, 350)["id"])
    assert badge(w, issue)["closed"] is True


# ---------------------------------------------------------------- the reminder
def test_the_reminder_goes_once_after_the_set_days_and_not_for_closed_ones(org, w):
    issue = _issue_expecting(w)
    assert services_in.remind_recovery() == 0  # too early
    later = timezone.now() + timedelta(days=4)
    assert services_in.remind_recovery(later) == 1
    assert Delivery.objects.filter(event_code="br.recovery.due").exists()
    assert services_in.remind_recovery(later) == 0  # once
    other = _issue_expecting(w, expected="10")
    BrIssueInfo.objects.filter(document_id=other).update(recovery_reminded_at=None)
    post(w, recovered(w, other, 10)["id"])  # fully recovered: nothing to remind
    assert services_in.remind_recovery(later) == 0
    assert issue


@pytest.mark.setting("br.recovery.remind_days")
def test_the_reminder_days_follow_the_setting(org, w):
    _issue_expecting(w)
    w.set("br.recovery.remind_days", 10)
    assert services_in.remind_recovery(timezone.now() + timedelta(days=4)) == 0
    assert services_in.remind_recovery(timezone.now() + timedelta(days=11)) == 1


# ---------------------------------------------------------------- the Store In-Charge
def test_with_the_incharge_step_on_the_receipt_waits_and_posts_on_approval(org, w):
    from apps.br_store import services

    services.save_override(w.admin, org, w.store.office, "direct_in", incharge=True, inspection=None)
    doc = make(w)
    assert go(w, doc["id"], "submit").json()["stage"] == "WAITING_INCHARGE" and on_hand(w) == 0
    instance = ApprovalInstance.objects.get(document_id=doc["id"], status=InstanceStatus.PENDING)
    inbox = send(client_for(w.incharge, org), "get", "/approvals/inbox/").json()["results"]
    row = next(x for x in inbox if x["document_id"] == doc["id"])
    assert (
        "1 line" in row["detail_en"] and "১ লাইন" in row["detail_bn"] and "৳" in row["detail_en"]
    )  # the approver sees what is being received, not a bare title
    engine.act(w.incharge, org, instance.pk, "APPROVE")
    assert on_hand(w) == 0  # checked by the In-Charge; it is stock when the AEN/SAEN says yes
    w.approve(doc["id"], w.aen)
    done = send(w.sk, "get", f"{IN}{doc['id']}/").json()
    assert done["stage"] == "POSTED" and on_hand(w) == D(10)
    told = Delivery.objects.get(event_code="br.stock_in.approved", channel="IN_APP")  # the page promises it
    assert told.recipient == BrReceiptInfo.objects.get(document_id=doc["id"]).created_by
    assert bangla_digits(done["number"]) in told.body and done["number"] in told.body_alt


def b_lines(doc, qty):
    return [
        {"item": x["item"], "pool": x["pool"], "grade": x["grade"], "qty": qty, "rate": x["rate"]} for x in doc["lines"]
    ]


def test_a_rejection_or_send_back_leaves_no_stock(org, w):
    from apps.br_store import services

    services.save_override(w.admin, org, w.store.office, "direct_in", incharge=True, inspection=None)
    first, second = make(w), make(w)
    go(w, first["id"], "submit")
    go(w, second["id"], "submit")
    engine.act(
        w.incharge,
        org,
        ApprovalInstance.objects.get(document_id=first["id"], status=InstanceStatus.PENDING).pk,
        "REJECT",
        "no",
    )
    engine.act(
        w.incharge,
        org,
        ApprovalInstance.objects.get(document_id=second["id"], status=InstanceStatus.PENDING).pk,
        "RETURN",
        "fix",
    )
    a, b = (send(w.sk, "get", f"{IN}{x['id']}/").json() for x in (first, second))
    assert (a["stage"], a["note"]) == ("REJECTED", "no") and (b["stage"], b["note"]) == ("DRAFT", "fix")
    assert on_hand(w) == 0
    # BUG-210: the keeper hears both answers, and corrects the same receipt
    for code, reason in (("rejected", "no"), ("sent_back", "fix")):
        told = Delivery.objects.get(event_code=f"br.stock_in.{code}", channel="IN_APP")
        assert (
            told.recipient == BrReceiptInfo.objects.get(document_id=second["id"]).created_by
            and reason in told.body
            and told.link == "/br/in/list"
        )
    row = next(x for x in send(w.sk, "get", IN).json()["results"] if x["id"] == second["id"])
    assert row["note"] == "fix"
    assert send(w.sk, "patch", f"{IN}{second['id']}/", {"lines": b_lines(b, "7")}).status_code == 200
    assert go(w, second["id"], "submit").json()["stage"] == "WAITING_INCHARGE"


def test_the_incharges_own_receipt_goes_to_the_aen(org, w):
    """CO-203: their own step is skipped, the next one never."""
    from apps.br_store import services

    services.save_override(w.admin, org, w.store.office, "direct_in", incharge=True, inspection=None)
    ssae = client_for(w.incharge, org)
    made = send(ssae, "post", IN, body(w)).json()
    papers(w, made["id"])
    assert send(ssae, "post", f"{IN}{made['id']}/submit/").json()["stage"] == "WAITING_INCHARGE"
    instance = ApprovalInstance.objects.get(document_id=made["id"])
    assert [x["resolver"] for x in instance.steps] == ["sub_division"] and w.incharge.pk not in instance.waiting_on
    assert on_hand(w) == 0
    w.approve(made["id"], w.aen)
    assert on_hand(w) == D(10)


def test_who_changed_a_draft_cannot_answer_it(org, w):
    """The keeper wrote it and the In-Charge changed it: the In-Charge is one of its writers now."""
    from apps.br_store import services

    services.save_override(w.admin, org, w.store.office, "direct_in", incharge=True, inspection=None)
    doc = make(w)
    changed = send(client_for(w.incharge, org), "patch", f"{IN}{doc['id']}/", {"header": {"from_whom": "Other"}})
    assert changed.status_code == 200, changed.json()
    go(w, doc["id"], "submit")
    assert w.incharge.pk not in ApprovalInstance.objects.get(document_id=doc["id"]).waiting_on


# ---------------------------------------------------------------- scope and lists
def test_another_store_cannot_see_or_touch_a_receipt(org, w):
    doc = make(w)
    other = client_for(holder(org, "SK-LKM"), org)
    assert send(other, "get", f"{IN}{doc['id']}/").status_code == 404
    for step in ("submit", "cancel"):
        assert send(other, "post", f"{IN}{doc['id']}/{step}/").status_code == 404
    assert send(other, "patch", f"{IN}{doc['id']}/", {"header": {}}).status_code == 404
    assert send(other, "get", IN).json()["results"] == []
    assert send(other, "get", IN + f"lookup/?office={CML}").status_code == 404
    assert send(other, "post", IN, body(w)).status_code == 404


def test_the_list_filters_by_stage_and_the_lookup_has_the_flags(org, w):
    a, b = make(w), make(w)
    post(w, a["id"])
    assert [r["id"] for r in send(w.sk, "get", IN + "?stage=POSTED").json()["results"]] == [a["id"]]
    assert {r["id"] for r in send(w.sk, "get", IN).json()["results"]} == {a["id"], b["id"]}
    look = send(w.sk, "get", IN + f"lookup/?office={CML}").json()
    assert look["rate_kinds"] == ["AGAINST_PR", "CONTRACT", "DIRECT"] and "RECOVERED" not in look["paper_kinds"]
    assert look["approvers"]["DIRECT"] == ["subdiv"] and look["late_reason_days"] == 3


def test_a_person_without_the_receive_permission_is_refused(org, w):
    assert send(client_for(w.aen, org), "get", IN).status_code == 403
    assert error_code(send(client_for(w.aen, org), "post", IN, body(w))) == "permission_denied"


def test_the_item_search_finds_by_code_or_name_and_is_scoped(org, w):
    code = w.store.item.code
    found = send(w.sk, "get", IN + f"items/?office={CML}&q={code[:3]}").json()
    assert w.store.item.code in [i["code"] for i in found] and "ft_in" in found[0]
    assert send(w.sk, "get", IN + f"items/?office={CML}&q=zzzzzz-none").json() == []
    other = client_for(holder(org, "SK-LKM"), org)
    assert send(other, "get", IN + f"items/?office={CML}").status_code == 404


def test_an_issue_that_expects_no_recovery_cannot_be_recovered_against(org, w):
    w.stock(1000)
    made = send(w.sk, "post", OUT, w.body(10)).json()
    send(w.sk, "post", f"{OUT}{made['id']}/submit/")
    w.set("br.otp.direct_out_enabled", False)
    assert send(w.sk, "post", f"{OUT}{made['id']}/confirm/").json()["stage"] == "POSTED"
    res = send(
        w.sk,
        "post",
        IN,
        body(w, kind="RECOVERED", qty="5", rate="0", pool="SAR", grade="US", header={"issue": made["id"]}),
    )
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "no_recovery_expected"


def test_each_receipt_kind_has_its_own_incharge_switch(org, w):
    from apps.br_store import policy, services
    from apps.br_store.services_in import txn_of

    services.save_override(w.admin, org, w.store.office, "in_project", incharge=False, inspection=None)
    services.save_override(w.admin, org, w.store.office, "in_contract", incharge=True, inspection=None)
    assert policy.incharge_required(w.store.office, txn_of("PROJECT")) is False
    assert policy.incharge_required(w.store.office, txn_of("CONTRACT")) is True  # its own switch is still on
    assert txn_of("DIRECT") == "direct_in" and txn_of("RECOVERED") == "in_recovered"


def test_only_a_live_store_moves_stock(org, w):
    from types import SimpleNamespace

    from apps.br_org import golive
    from apps.br_org.models import OfficeStatus
    from apps.inventory.models import TransactionType

    office = w.store.office
    kinds = TransactionType.values  # every kind there is, also one that is added later

    def moves(kind: str) -> bool:
        txn = SimpleNamespace(warehouse_id=office.warehouse_id, txn_type=kind, source_doc_type="br_store.document")
        try:
            golive.on_posted(txn, None, None)
        except ValidationFailed:
            return False
        return True

    allowed = {
        OfficeStatus.LIVE: set(kinds),
        OfficeStatus.PREPARING: {"OPENING"},
        OfficeStatus.PROPOSED: set(),
        OfficeStatus.CLOSED: set(),
    }
    for status, wanted in allowed.items():
        office.status = status
        office.save(update_fields=["status"])
        assert {k for k in kinds if moves(k)} == wanted, status


def test_a_priced_receipt_moves_the_dashboard_value_the_pool_split_and_the_trend_by_quantity_times_rate(org, w):
    from django.core.cache import cache

    from apps.br_dash import selectors as dash_selectors
    from apps.br_dash import services as dash_services

    def value() -> D:
        cache.clear()
        data = send(w.sk, "get", "/dashboard/KEEPER/").json()
        assert sum(D(str(p["value"])) for p in data["by_pool"]) == D(
            str(next(k for k in data["kpis"] if k["key"] == "stock_value")["value"])
        )
        return D(str(next(k for k in data["kpis"] if k["key"] == "stock_value")["value"]))

    before = value()
    post(w, make(w, qty="10", rate="25")["id"])  # 10 at 25 = 250, grade New (factor 1)
    after = value()
    assert after - before == D("250")
    dash_services.snapshot_office(w.store.office, timezone.localdate())
    assert dash_selectors.trend([w.store.office], timezone.localdate())[-1]["value"] == after


def test_a_posted_receipt_prints_as_a_bangla_pdf_and_a_draft_or_outsider_gets_nothing(org, w):
    """4.4 / D-BR-056: core's print route serves `stock_in/<id>/print/receipt/` for the store's people only."""
    doc = make(w)
    url = f"/api/v1/documents/stock_in/{doc['id']}/print/receipt/"
    assert w.sk.get(url).status_code == 404  # still a draft: nothing is printed
    assert post(w, doc["id"])["stage"] == "POSTED"
    res = w.sk.get(url)
    assert res.status_code == 200 and res["Content-Type"] == "application/pdf"
    assert b"".join(res.streaming_content).startswith(b"%PDF")
    outsider = client_for(holder(org, "SK-FNI"), org)
    assert outsider.get(url).status_code == 404


def test_the_incharge_reads_the_source_and_the_papers_of_a_waiting_receipt(org, w):
    """Chrome walk 6: the approver saw neither the purchase requisition nor the bill that was attached."""
    from apps.br_store import services

    services.save_override(w.admin, org, w.store.office, "in_project", incharge=True, inspection=None)
    src = {"source": {"title_bn": "প্রকল্প", "reference_no": "C-1", "date": "2026-12-01"}}
    doc = make(w, kind="PROJECT", pool="SAR", header=src)
    assert go(w, doc["id"], "submit").json()["stage"] == "WAITING_INCHARGE"
    BrReceiptInfo.objects.filter(document_id=doc["id"]).update(pr_ref="PR-2026-000009")
    read = send(client_for(w.incharge, org), "get", f"/approvals/{doc['id']}/").json()
    assert {f["key"]: f["value_en"] for f in read["facts"]}["pr"] == "PR-2026-000009"
    [paper] = read["papers"]
    assert paper["name"] and paper["id"]
    link = client_for(w.incharge, org).get(f"/api/v1/attachments/{paper['id']}/download-url/")
    assert link.status_code == 200 and link.json()["url"]


# ---------------------------------------------------------------- the list of sources
def test_a_source_is_corrected_and_marked_finished_by_its_own_store_only(org, w):
    batch = SourceBatch.objects.create(organization=org, office=w.store.office, kind="PROJECT", title_bn="পুরনো নাম")
    make(w, kind="PROJECT", pool="SAR", header={"source": {"id": str(batch.pk)}})
    url = f"{IN}batches/{batch.pk}/"
    res = send(w.sk, "patch", url, {"title_bn": "নতুন নাম", "is_active": False})
    assert res.status_code == 200 and res.json()["title_bn"] == "নতুন নাম"
    assert send(w.sk, "patch", url, {"title_bn": " "}).status_code == 400
    rows = send(w.sk, "get", f"{IN}batches/?office={CML}").json()["results"]
    assert [(x["title_bn"], x["is_active"], x["receipts"]) for x in rows] == [("নতুন নাম", False, 1)]
    assert send(w.sk, "get", f"{IN}lookup/?office={CML}").json()["batches"] == []
    again = send(w.sk, "post", IN, body(w, kind="PROJECT", pool="SAR", header={"source": {"id": str(batch.pk)}}))
    assert again.status_code == 400 and again.json()["error"]["details"][0]["code"] == "retired"
    own = BrReceiptInfo.objects.get(source_batch=batch)  # the receipt that already has it can still be corrected
    header = {"received_on": "2026-12-20", "late_reason": "Papers came later", "source": {"id": str(batch.pk)}}
    assert send(w.sk, "patch", f"{IN}{own.document_id}/", {"header": header}).status_code == 200
    away = client_for(holder(org, "SK-LKM"), org)
    assert send(away, "patch", url, {"title_bn": "x"}).status_code == 404
    assert send(away, "get", f"{IN}batches/?office={CML}").status_code == 404
