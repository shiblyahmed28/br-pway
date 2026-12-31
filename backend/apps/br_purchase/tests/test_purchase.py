"""5.3: purchase requisition. Draft, chain with reduced quantities, the CE threshold, supply through stock in against
the PR (partly, then closed), the DEN's close or cancel, the open-lines picker and the office scope."""

from __future__ import annotations

import uuid
from decimal import Decimal as D
from typing import Any

import pytest

from apps.br_comms.models import Delivery
from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import send
from apps.br_org.tests.test_scope import holder
from apps.br_purchase.models import PurchaseRequisition, ReceiptLink
from apps.br_store import rulebook
from apps.br_store import services as store_services
from apps.br_store.tests.test_direct_out import CML, World
from apps.br_store.tests.test_stock_in import IN, body, go, papers
from core.common.exceptions import ValidationFailed
from core.organizations.tests.fixtures import client_for
from core.settings_registry import selectors as settings_selectors
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db

PR = "/purchase-requisitions/"


class People(World):
    """The store's people, with the browser sessions this file needs."""

    def __init__(self, org, store) -> None:
        super().__init__(org, store)
        self.ssae = client_for(self.incharge, org)
        self.aen_c, self.den_c = client_for(self.aen, org), client_for(self.den, org)


@pytest.fixture
def w(org):
    world = People(org, build_store(org))
    for kind in ("direct_in", "in_against_pr", "in_project", "in_contract", "in_section_rehab", "in_recovered"):
        store_services.save_override(world.admin, org, world.store.office, kind, incharge=False, inspection=None)
    return world


def lines(w, qty="100", rate="50"):
    return [{"item": str(w.store.item.pk), "pool": "IMP", "qty": qty, "est_rate": rate}]


def draft(w, qty="100", rate="50"):
    res = send(
        w.ssae, "post", PR, {"office": CML, "justification": "রেল ক্লিপ কিনতে হবে", "lines": lines(w, qty, rate)}
    )
    assert res.status_code == 201, res.json()
    return res.json()


def act(client, pk, step, body=None):
    return send(client, "post", f"{PR}{pk}/{step}/", body)


def approved(w, qty="100", cut=None):
    made = draft(w, qty)
    assert act(w.ssae, made["id"], "submit").json()["status"] == "IN_APPROVAL"
    first = act(w.aen_c, made["id"], "approve", {"quantities": {"1": cut}} if cut else {})
    assert first.status_code == 200 and first.json()["status"] == "IN_APPROVAL", first.json()
    done = act(w.den_c, made["id"], "approve")
    assert done.json()["status"] == "APPROVED_AWAITING_SUPPLY", done.json()
    return done.json()


def receive(w, pr_no, qty):
    doc = send(w.sk, "post", IN, body(w, kind="AGAINST_PR", qty=qty, header={"pr_ref": pr_no}))
    assert doc.status_code == 201, doc.json()
    papers(w, doc.json()["id"])
    sent = go(w, doc.json()["id"], "submit")
    if sent.status_code == 200:
        w.approve(doc.json()["id"], w.aen)
        return send(w.sk, "get", f"{IN}{doc.json()['id']}/")
    return sent


def test_approved_then_partly_received_then_closed(org, w):
    made = draft(w)
    assert made["status"] == "DRAFT" and made["no"].startswith("PR") and made["est_total"] == 5000
    assert act(w.ssae, made["id"], "submit").json()["status"] == "IN_APPROVAL"
    assert act(w.aen_c, made["id"], "approve", {"quantities": {"1": "80"}}).json()["status"] == "IN_APPROVAL"
    pr = act(w.den_c, made["id"], "approve").json()
    assert pr["status"] == "APPROVED_AWAITING_SUPPLY" and pr["lines"][0]["approved_qty"] == 80
    assert receive(w, pr["no"], "50").json()["stage"] == "POSTED"
    got = send(w.sk, "get", f"{PR}{pr['id']}/").json()
    assert got["status"] == "PARTLY_RECEIVED" and got["lines"][0]["qty_received"] == 50 and got["percent"] == 62
    over = send(w.sk, "post", IN, body(w, kind="AGAINST_PR", qty="40", header={"pr_ref": pr["no"]}))
    assert over.status_code == 400 and over.json()["error"]["details"][0]["code"] == "over_approved"
    assert receive(w, pr["no"], "30").json()["stage"] == "POSTED"
    done = send(w.sk, "get", f"{PR}{pr['id']}/").json()
    assert done["status"] == "CLOSED" and done["lines"][0]["done"] is True and done["percent"] == 100
    assert ReceiptLink.objects.filter(pr_line__pr_id=pr["id"]).count() == 2
    assert (
        Delivery.objects.filter(event_code="br.pr.submitted").exists()
        and Delivery.objects.filter(event_code="br.pr.approved").exists()
        and Delivery.objects.filter(event_code="br.pr.received").exists()
    )
    assert (
        send(w.sk, "post", IN, body(w, kind="AGAINST_PR", qty="1", header={"pr_ref": pr["no"]})).json()["error"][
            "details"
        ][0]["code"]
        == "pr_not_open"
    )


def test_the_page_offers_approval_to_the_person_it_waits_for(org, w):
    """The page never showed the buttons: it asked core's helper that knows ordinary requisitions only."""
    made = draft(w)
    act(w.ssae, made["id"], "submit")

    def offered(client):
        return send(client, "get", f"{PR}{made['id']}/").json()["can_approve"]

    assert offered(w.aen_c) and not offered(w.den_c) and not offered(w.ssae)
    act(w.aen_c, made["id"], "approve")
    assert offered(w.den_c) and not offered(w.aen_c)
    act(w.den_c, made["id"], "approve")
    assert not offered(w.den_c)


def test_a_stock_in_needs_an_open_pr_and_a_line_on_it(org, w):
    made = draft(w)
    not_open = send(w.sk, "post", IN, body(w, kind="AGAINST_PR", qty="1", header={"pr_ref": made["no"]}))
    assert not_open.json()["error"]["details"][0]["code"] == "pr_not_open"  # still a draft
    open_pr = approved(w)
    other = send(w.sk, "post", IN, body(w, kind="AGAINST_PR", qty="1", pool="SAR", header={"pr_ref": open_pr["no"]}))
    assert other.json()["error"]["details"][0]["code"] == "pool_differs"  # the PR asked for Imprest stock (D-BR-051)
    with_reason = send(
        w.sk, "post", IN,
        body(w, kind="AGAINST_PR", qty="1", pool="SAR", header={"pr_ref": open_pr["no"], "pool_reason": "SAR came"}),
    )  # fmt: skip
    assert with_reason.status_code == 201, with_reason.json()
    foreign = body(w, kind="AGAINST_PR", qty="1", header={"pr_ref": open_pr["no"]})
    foreign["lines"][0]["item"] = str(build_store(org, name="Never asked for").item.pk)
    stranger = send(w.sk, "post", IN, foreign)
    assert stranger.json()["error"]["details"][0]["code"] == "not_on_pr"  # an item the PR never asked for
    assert send(w.sk, "post", IN, body(w, kind="AGAINST_PR", qty="1", header={"pr_ref": "PR/none"})).status_code == 400


def test_open_lines_list_what_is_still_to_come(org, w):
    pr = approved(w, cut="60")
    receive(w, pr["no"], "20")
    rows = send(w.sk, "get", f"{PR}open-lines/?office={CML}").json()["results"]
    assert (
        rows[0]["no"] == pr["no"]
        and rows[0]["lines"][0]["remaining"] == 40
        and rows[0]["lines"][0]["approved_qty"] == 60
    )
    assert send(w.sk, "get", f"{PR}open-lines/?office=SSAE/WAY-FNI").status_code == 404


def test_a_draft_can_be_edited_and_cancelled_but_not_after_submit(org, w):
    made = draft(w)
    edited = send(w.ssae, "patch", f"{PR}{made['id']}/", {"lines": lines(w, "10", "10")}).json()
    assert edited["est_total"] == 100 and edited["lines"][0]["qty"] == 10
    assert act(w.ssae, made["id"], "cancel").json()["status"] == "CANCELLED"
    second = draft(w)
    act(w.ssae, second["id"], "submit")
    assert send(w.ssae, "patch", f"{PR}{second['id']}/", {"justification": "x"}).status_code == 409
    assert act(w.ssae, second["id"], "cancel").status_code == 409


def test_bad_lines_and_a_missing_reason_are_refused(org, w):
    base = {"office": CML, "justification": "x"}
    assert send(w.ssae, "post", PR, {**base, "lines": []}).status_code == 400
    assert send(w.ssae, "post", PR, {**base, "lines": [{**lines(w)[0], "qty": "0"}]}).status_code == 400
    assert send(w.ssae, "post", PR, {**base, "lines": [{**lines(w)[0], "est_rate": "-1"}]}).status_code == 400
    assert (
        send(w.ssae, "post", PR, {**base, "lines": lines(w) * 2}).status_code == 400
    )  # one line per item and category
    assert send(w.ssae, "post", PR, {"office": CML, "justification": " ", "lines": lines(w)}).status_code == 400


def test_an_approver_cannot_ask_for_more_than_was_asked(org, w):
    made = draft(w)
    act(w.ssae, made["id"], "submit")
    res = act(w.aen_c, made["id"], "approve", {"quantities": {"1": "101"}})
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "over_asked"
    assert act(w.aen_c, made["id"], "approve", {"quantities": {"9": "1"}}).status_code == 400
    assert send(w.aen_c, "get", f"{PR}{made['id']}/").json()["lines"][0]["approved_qty"] is None  # nothing half done


def test_send_back_returns_a_draft_and_reject_ends_it(org, w):
    made = draft(w)
    act(w.ssae, made["id"], "submit")
    assert act(w.aen_c, made["id"], "send-back", {}).status_code == 400  # a reason is needed
    back = act(w.aen_c, made["id"], "send-back", {"comment": "দাম কম"}).json()
    assert back["status"] == "DRAFT" and back["note"] == "দাম কম"
    act(w.ssae, made["id"], "submit")
    gone = act(w.aen_c, made["id"], "reject", {"comment": "no budget"}).json()
    assert gone["status"] == "REJECTED" and gone["note"] == "no budget"
    assert act(w.ssae, made["id"], "submit").status_code == 409


@pytest.mark.setting("br.pr.ce_threshold")
def test_above_the_threshold_the_zone_signs_too(org, w):
    settings_services.set_value(w.admin, "br.pr.ce_threshold", 1000, organization=org)
    settings_selectors.bump_version()
    made = draft(w)
    pr = PurchaseRequisition.objects.get(pk=made["id"])

    def asked():
        return [step.resolver for step in rulebook.steps("purchase", pr.office, value=pr.est_total)]

    assert asked() == ["sub_division", "division", "zone"]
    settings_services.set_value(w.admin, "br.pr.ce_threshold", 2000000, organization=org)
    settings_selectors.bump_version()
    assert asked() == ["sub_division", "division"]


def test_the_den_closes_or_cancels_but_only_the_den(org, w):
    pr = approved(w)
    assert act(w.aen_c, pr["id"], "close", {"reason": "x"}).status_code == 403
    assert act(w.den_c, pr["id"], "close", {"reason": ""}).status_code == 400
    assert act(w.den_c, pr["id"], "close", {"reason": "no longer needed"}).json()["status"] == "CANCELLED"
    second = approved(w)
    receive(w, second["no"], "10")
    stopped = act(w.den_c, second["id"], "close", {"reason": "rest not needed"}).json()
    assert stopped["status"] == "CLOSED" and stopped["closed_reason"] == "rest not needed"
    assert act(w.den_c, second["id"], "close", {"reason": "again"}).status_code == 409


def test_another_store_never_sees_a_requisition(org, w):
    pr = approved(w)
    fni = build_store(org, key="SSAE/WAY-FNI", name="Feni plate")
    outside = client_for(holder(org, "SSAE-FNI"), org)
    assert fni.office.key == "SSAE/WAY-FNI"
    assert send(outside, "get", f"{PR}{pr['id']}/").status_code == 404
    assert send(outside, "get", PR).json()["count"] == 0
    assert act(outside, pr["id"], "submit").status_code == 404
    assert send(outside, "post", PR, {"office": CML, "justification": "x", "lines": lines(w)}).status_code == 404
    assert (
        send(w.den_c, "get", PR).json()["count"] == 1
        and send(w.aen_c, "get", f"{PR}?status=CLOSED").json()["count"] == 0
    )
    assert D(1) == 1


def test_two_drafts_cannot_together_receive_more_than_approved(org, w):
    pr = approved(w, cut="80")
    drafts = []
    for _ in range(2):  # both pass the draft check: nothing is received yet
        doc = send(w.sk, "post", IN, body(w, kind="AGAINST_PR", qty="80", header={"pr_ref": pr["no"]}))
        assert doc.status_code == 201
        papers(w, doc.json()["id"])
        drafts.append(doc.json()["id"])
    for pk in drafts:  # nor when they are sent
        assert go(w, pk, "submit").status_code == 200
    w.approve(drafts[0], w.aen)
    with pytest.raises(ValidationFailed) as refused:
        w.approve(drafts[1], w.aen)
    assert refused.value.details[0]["code"] in ("over_approved", "pr_not_open")
    assert send(w.sk, "get", f"{PR}{pr['id']}/").json()["lines"][0]["qty_received"] == 80


def test_a_receipt_drafted_before_the_den_stopped_the_pr_cannot_post(org, w):
    pr = approved(w)
    doc = send(w.sk, "post", IN, body(w, kind="AGAINST_PR", qty="10", header={"pr_ref": pr["no"]})).json()
    papers(w, doc["id"])
    assert act(w.den_c, pr["id"], "close", {"reason": "stop"}).json()["status"] == "CANCELLED"
    res = go(w, doc["id"], "submit")
    assert res.status_code == 400 and res.json()["error"]["details"][0]["code"] == "pr_not_open"
    assert send(w.sk, "get", f"{PR}{pr['id']}/").json()["status"] == "CANCELLED"


def test_a_blank_or_written_zero_quantity_is_handled(org, w):
    made = draft(w)
    act(w.ssae, made["id"], "submit")
    assert act(w.aen_c, made["id"], "approve", {"quantities": {"1": ""}}).status_code == 200  # blank: as asked
    assert send(w.den_c, "get", f"{PR}{made['id']}/").json()["lines"][0]["approved_qty"] is None
    done = act(w.den_c, made["id"], "approve", {"quantities": {"1": "0.00"}})
    assert done.status_code == 200 and done.json()["lines"][0]["approved_qty"] == 0


def test_a_later_approver_cannot_undo_an_earlier_cut_and_the_estimate_follows(org, w):
    made = draft(w, qty="100", rate="50")
    act(w.ssae, made["id"], "submit")
    assert act(w.aen_c, made["id"], "approve", {"quantities": {"1": "60"}}).status_code == 200
    up = act(w.den_c, made["id"], "approve", {"quantities": {"1": "90"}})
    assert up.status_code == 400 and up.json()["error"]["details"][0]["code"] == "over_asked"
    done = act(w.den_c, made["id"], "approve", {"quantities": {"1": "40"}}).json()
    assert done["status"] == "APPROVED_AWAITING_SUPPLY" and done["est_total"] == 2000  # 40 x 50, not 100 x 50


def test_a_requisition_with_nothing_approved_is_cancelled_not_left_waiting(org, w):
    made = draft(w)
    act(w.ssae, made["id"], "submit")
    act(w.aen_c, made["id"], "approve", {"quantities": {"1": "0"}})
    done = act(w.den_c, made["id"], "approve").json()
    assert done["status"] == "CANCELLED" and done["closed_reason"] == "Nothing was approved."


def test_reject_needs_a_comment_and_an_outsider_cannot_approve_or_close(org, w):
    pr = approved(w)
    open_one = draft(w)
    act(w.ssae, open_one["id"], "submit")
    assert act(w.aen_c, open_one["id"], "reject", {}).status_code == 400
    build_store(org, key="SSAE/WAY-FNI", name="Feni plate")
    outside = client_for(holder(org, "SSAE-FNI"), org)
    assert act(outside, open_one["id"], "approve").status_code in (403, 404)
    assert act(outside, pr["id"], "close", {"reason": "x"}).status_code in (403, 404)
    rows = send(w.sk, "get", f"{PR}open-lines/?office={CML}").json()["results"]
    assert rows[0]["lines"][0]["ft_in"] is False and rows[0]["lines"][0]["uom"]


def test_above_the_threshold_the_zone_step_runs_through_the_engine(org, w):
    settings_services.set_value(w.admin, "br.pr.ce_threshold", 1000, organization=org)
    settings_selectors.bump_version()
    ce = client_for(holder(org, "CE-E"), org)
    made = draft(w)
    assert act(w.ssae, made["id"], "submit").json()["status"] == "IN_APPROVAL"
    assert act(w.aen_c, made["id"], "approve").json()["status"] == "IN_APPROVAL"
    assert act(w.den_c, made["id"], "approve").json()["status"] == "IN_APPROVAL"  # the zone has not signed yet
    assert act(ce, made["id"], "approve").json()["status"] == "APPROVED_AWAITING_SUPPLY"


def test_a_receipt_row_that_no_pr_line_covers_is_refused_not_skipped(org, w):
    """review 5, N2: `on_receipt` used to skip such a row, so stock could post that the PR never asked for."""
    from types import SimpleNamespace

    from apps.br_purchase import services as purchase_services
    from apps.br_purchase.models import PurchaseRequisition
    from core.common.exceptions import ValidationFailed

    pr = approved(w)
    row = PurchaseRequisition.objects.get(pk=pr["id"])
    info: Any = SimpleNamespace(
        organization=row.organization, office=row.office, pr_ref=row.no, updated_by=None, note=""
    )
    with pytest.raises(ValidationFailed):
        purchase_services.on_receipt(info, [{"item": uuid.uuid4(), "pool": "IMP", "qty": "1"}])


def test_a_category_the_item_may_not_be_held_in_is_refused_at_once(org, w):
    """Audit 10.2: such a requisition went up to the DEN and then the delivered items could not be received."""
    from apps.inventory.models import ItemPool, StockPool

    pet = StockPool.objects.get(organization=org, code="PET")
    ItemPool.objects.filter(item=w.store.item).delete()
    ItemPool.objects.create(organization=org, item=w.store.item, pool=pet)
    wrong = send(w.ssae, "post", PR, {"office": CML, "justification": "x", "lines": lines(w)})
    assert wrong.status_code == 400
    assert wrong.json()["error"]["details"][0]["code"] == "pool_not_allowed"
    assert pet.name_en in wrong.json()["error"]["message_en"]  # it says which one to choose
    right = [{**lines(w)[0], "pool": "PET"}]
    assert send(w.ssae, "post", PR, {"office": CML, "justification": "x", "lines": right}).status_code == 201


def test_a_draft_whose_category_was_closed_since_is_refused_when_it_is_sent(org, w):
    from apps.inventory.models import ItemPool, StockPool

    made = draft(w)
    pet = StockPool.objects.get(organization=org, code="PET")
    ItemPool.objects.filter(item=w.store.item).delete()
    ItemPool.objects.create(organization=org, item=w.store.item, pool=pet)
    sent = send(w.ssae, "post", f"{PR}{made['id']}/submit/")
    assert sent.status_code == 400 and sent.json()["error"]["details"][0]["code"] == "pool_not_allowed"
    assert send(w.sk, "get", f"{PR}{made['id']}/").json()["status"] == "DRAFT"
