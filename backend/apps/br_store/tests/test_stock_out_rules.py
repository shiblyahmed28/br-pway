# ruff: noqa: E501
"""13.3: who answers a direct stock out, whose code lets it go, "not my instruction", the messages and the daily list."""

from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal as D

import pytest
from django.core import mail
from django.utils import timezone

from apps.br_comms.models import Delivery, OtpChallenge, SmsOutbox
from apps.br_comms.tests.helpers import last_code
from apps.br_items.tests.world import build_store
from apps.br_org.tests.test_api import error_code, send
from apps.br_org.tests.test_scope import holder
from apps.br_store import services_code, services_daily, services_out
from apps.br_store.models import BrIssueInfo, IssueStage
from apps.br_store.tests.test_direct_out import CML, URL, World, holds
from apps.br_store.tests.test_waiting import as_ssae  # noqa: F401  (fixture)
from apps.inventory.models import InventoryBalance, InventoryTransaction, ItemPool, StockPool
from apps.inventory.services import reservations
from apps.masterdata.models import Item
from apps.workflow.models import ApprovalInstance, InstanceStatus
from core.accounts.models import User
from core.audit.models import AuditLog
from core.common.digits import bangla_digits
from core.organizations.tests.fixtures import client_for
from core.rbac.models import RoleAssignment
from core.settings_registry import services as settings_services

pytestmark = pytest.mark.django_db

RULE = "br.approval.direct_out"
WHOSE = "br.otp.direct_out_recipient"


@pytest.fixture
def w(org):
    world = World(org, build_store(org))
    # the demo people hold the post too: here the store has the one SSAE of these tests
    RoleAssignment.objects.filter(role__code="SSAE-CML").exclude(user=world.incharge).update(is_active=False)
    world.stock(2000)
    return world


@pytest.fixture
def ssae(org, w):
    return client_for(w.incharge, org)


def on_hand(w):
    rows = InventoryBalance.objects.filter(warehouse=w.store.office.warehouse, item=w.store.item)
    return sum(r.on_hand for r in rows)


def sent_by(client, w, qty, **more):
    made = send(client, "post", URL, {**w.body(qty), **more})
    assert made.status_code == 201, made.json()
    return send(client, "post", f"{URL}{made.json()['id']}/submit/").json()


def ready(w, qty=10):
    doc = w.create(qty)
    assert w.go(doc["id"], "submit").json()["stage"] == "READY"
    return doc["id"]


def ask(w, pk):
    mail.outbox.clear()
    res = w.go(pk, "otp")
    assert res.status_code == 200, res.json()
    return res.json()["challenges"], last_code()


def give(w, pk, challenges, code, role="incharge"):
    return w.go(pk, "confirm", codes={role: {"challenge_id": challenges[role]["challenge_id"], "code": code}})


def why(res):
    return res.json()["error"]["details"][0]["code"]


def wrong(code):
    return "000000" if code != "000000" else "111111"


# ---------------------------------------------------------------- the setting: never, above the limit, always
@pytest.mark.setting("br.approval.direct_out")
@pytest.mark.parametrize("writer", ["keeper", "ssae"])
@pytest.mark.parametrize(
    ("mode", "within", "above"),
    [("never", "READY", "READY"), ("above_limit", "READY", "WAITING_TIER"), ("always", "WAITING_TIER", "WAITING_TIER")],
)
def test_the_three_choices(org, w, ssae, writer, mode, within, above):
    client = w.sk if writer == "keeper" else ssae
    w.limit(per_issue=100)
    w.set(RULE, mode)
    assert send(client, "get", f"{URL}lookup/?office={CML}").json()["approval"] == mode
    for qty, stage in ((50, within), (150, above)):
        doc = sent_by(client, w, qty)
        assert doc["stage"] == stage and doc["children"] == [], (mode, qty)
        if stage == "WAITING_TIER":
            assert w.go(doc["id"], "otp").status_code == 409
            instance = ApprovalInstance.objects.get(document_id=doc["id"], status=InstanceStatus.PENDING)
            assert [s["resolver"] for s in instance.steps] == ["sub_division"]
            assert w.aen.pk in instance.waiting_on and w.incharge.pk not in instance.waiting_on
            w.approve(doc["id"], w.aen)
            assert w.get(doc["id"])["stage"] == "READY"


def test_the_choice_is_per_store(org, w):
    warehouse = w.store.office.warehouse_id
    settings_services.set_value(w.admin, RULE, "always", organization=org, warehouse_id=warehouse)
    assert sent_by(w.sk, w, 5)["stage"] == "WAITING_TIER"
    settings_services.set_value(w.admin, RULE, "never", organization=org, warehouse_id=warehouse)
    assert sent_by(w.sk, w, 5)["stage"] == "READY"


def test_300_clips_80_liners_and_20_bolts(org, w):
    """The two lines within their limit are issued now, the clips wait for the AEN/SAEN on a paper of their own."""
    clip = w.store.item
    pool = StockPool.objects.get(organization=org, code="IMP")
    others = []
    for code, name in (("T-LINER", "Liner"), ("T-BOLT", "Bolt")):
        item = Item.objects.create(
            organization=org, code=code, name_en=name, name_bn=name, category=clip.category, item_type=clip.item_type, base_uom=clip.base_uom,
            issue_uom=clip.issue_uom, purchase_uom=clip.purchase_uom,
        )  # fmt: skip
        if ItemPool.objects.filter(organization=org, item=clip).exists():
            ItemPool.objects.create(organization=org, item=item, pool=pool)
        w.store.receive(500, "IMP", item=item)
        others.append(item)
    w.limit(per_issue=200)
    extra = [
        {"item": str(i.pk), "pool": "IMP", "grade": "NEW", "qty": q} for i, q in zip(others, ("80", "20"), strict=True)
    ]
    doc = send(w.sk, "post", URL, w.body(300, extra_lines=extra)).json()
    sent = w.go(doc["id"], "submit").json()
    assert sent["stage"] == "READY" and [x["item_code"] for x in sent["lines"]] == ["T-LINER", "T-BOLT"]
    child = w.get(sent["children"][0])
    assert child["stage"] == "WAITING_TIER" and child["split_parent"] == doc["id"]
    assert [(x["item_code"], D(str(x["qty"]))) for x in child["lines"]] == [(clip.code, D(300))]
    assert w.finish(doc["id"]).json()["stage"] == "POSTED"
    assert on_hand(w) == 2000  # the clips are still there
    w.approve(child["id"], w.aen)
    assert w.finish(child["id"]).json()["stage"] == "POSTED" and on_hand(w) == 1700


def test_a_paper_sent_before_13_3_still_finds_its_way(org, w):
    """The In-Charge step is gone; one that was waiting for it when the system was updated can still be answered."""
    from apps.br_store import chains
    from apps.workflow.services import engine

    doc = w.create(10)
    chains.ensure_workflow(w.keeper, org, services_out.INCHARGE_TYPE, w.store.office, ["office_in_charge"], "পুরোনো")
    engine.submit(w.keeper, org, services_out.INCHARGE_TYPE, doc["id"])
    BrIssueInfo.objects.filter(document_id=doc["id"]).update(stage=IssueStage.WAITING_INCHARGE)
    w.approve(doc["id"], w.incharge)
    assert w.get(doc["id"])["stage"] == "READY"


# ---------------------------------------------------------------- whose code
def test_the_code_goes_to_the_ssae_and_the_keeper_types_it(org, w):
    pk = ready(w, 25)
    challenges, code = ask(w, pk)
    assert list(challenges) == ["incharge"]
    assert OtpChallenge.objects.get(pk=challenges["incharge"]["challenge_id"]).user_id == w.incharge.pk
    told = Delivery.objects.get(event_code="br.direct_out.code_sent", channel="IN_APP", recipient=w.incharge)
    assert "রহিম" in told.body and "২৫" in told.body
    letter = str(mail.outbox[0].body)
    assert "Do not share" not in letter and "only if you agree" in letter and "রাজি থাকলে" in letter
    done = give(w, pk, challenges, code)
    assert done.status_code == 200 and done.json()["stage"] == "POSTED" and done.json()["challan_no"]
    assert on_hand(w) == 1975


def test_the_ssae_who_enters_it_gets_the_code_too(org, w, ssae):
    doc = sent_by(ssae, w, 10)
    mail.outbox.clear()
    asked = send(ssae, "post", f"{URL}{doc['id']}/otp/").json()["challenges"]
    assert OtpChallenge.objects.get(pk=asked["incharge"]["challenge_id"]).user_id == w.incharge.pk
    assert not Delivery.objects.filter(event_code="br.direct_out.code_sent").exists()  # they are at the page already
    codes = {"incharge": {"challenge_id": asked["incharge"]["challenge_id"], "code": last_code()}}
    assert send(ssae, "post", f"{URL}{doc['id']}/confirm/", {"codes": codes}).json()["stage"] == "POSTED"


def test_the_message_names_the_receiver_the_number_of_items_and_the_main_one(org, w, settings):
    settings.BR_DEMO_MODE = True  # else the mock outbox does not keep the text of a code
    w.set("br.otp.channel", "sms")
    from apps.br_org.models import Employee

    Employee.objects.filter(user=w.incharge).delete()
    Employee.objects.create(
        organization=org, name_bn="ইনচার্জ", name_en="In-Charge", office=w.store.office, mobile="01711000077",
        user=w.incharge, designation=w.man.designation, staff_type="OTHER",
    )  # fmt: skip
    pk = ready(w, 25)
    SmsOutbox.objects.all().delete()
    w.go(pk, "otp")
    text = SmsOutbox.objects.latest("created_at").text
    name = w.store.item.name_bn or w.store.item.name_en
    for part in ("রহিম", "১টি মাল", name[:20], "২৫"):
        assert part in text, text
    assert len(text) <= 201  # three parts


def test_the_acting_person_gets_the_code_and_an_older_code_no_longer_counts(org, w, as_ssae):  # noqa: F811
    w.aen.email = "aen@example.test"
    w.aen.save()
    pk = ready(w)
    challenges, code = ask(w, pk)
    as_ssae(w.aen)
    refused = give(w, pk, challenges, code)
    assert refused.status_code == 400 and why(refused) == "otp_required" and on_hand(w) == 2000
    OtpChallenge.objects.all().delete()
    from django.core.cache import cache

    cache.clear()  # the minute between two codes is over
    challenges, code = ask(w, pk)
    assert OtpChallenge.objects.get(pk=challenges["incharge"]["challenge_id"]).user_id == w.aen.pk
    assert give(w, pk, challenges, code).json()["stage"] == "POSTED"


def test_a_store_without_an_ssae_says_so(org, w):
    pk = ready(w)
    RoleAssignment.objects.filter(role__br_profile__post="SSAE").update(is_active=False)
    res = w.go(pk, "otp")
    assert res.status_code == 422 and error_code(res) == "no_in_charge"


@pytest.mark.setting("br.otp.direct_out_recipient")
def test_whose_code_the_setting_asks_for(org, w):
    def roles():
        pk = ready(w)
        return pk, w.go(pk, "otp").json()["challenges"]

    def owner(challenges, role):
        return OtpChallenge.objects.get(pk=challenges[role]["challenge_id"]).user_id

    assert list(roles()[1]) == ["incharge"]
    w.set(WHOSE, "issuer")
    _, got = roles()
    assert list(got) == ["issuer"] and owner(got, "issuer") == w.keeper.pk
    w.set(WHOSE, "receiver")
    assert list(roles()[1]) == ["receiver"]
    w.set(WHOSE, "both")
    _, got = roles()
    assert set(got) == {"incharge", "receiver"} and owner(got, "incharge") == w.incharge.pk


def test_both_codes_are_needed_when_the_receiver_confirms_too(org, w):
    import re

    w.set(WHOSE, "both")
    pk = ready(w)
    challenges, _ = ask(w, pk)
    mails = {m.to[0]: re.findall(r"\b([0-9]{6})\b", str(m.body))[0] for m in mail.outbox}
    codes = {
        role: {"challenge_id": challenges[role]["challenge_id"], "code": mails[address]}
        for role, address in (("incharge", "ssae@example.test"), ("receiver", "rahim@example.test"))
    }
    assert w.go(pk, "confirm", codes={"incharge": codes["incharge"]}).status_code == 400
    bad = {**codes, "receiver": {**codes["receiver"], "code": wrong(codes["receiver"]["code"])}}
    assert why(w.go(pk, "confirm", codes=bad)) == "otp_invalid" and on_hand(w) == 2000
    # the SSAE's code was right a moment ago: it is not asked again
    assert w.go(pk, "confirm", codes={"receiver": codes["receiver"]}).json()["stage"] == "POSTED"


# ---------------------------------------------------------------- wrong, expired and used codes
def test_no_wrong_expired_or_used_code_changes_the_stock(org, w):
    pk = ready(w)
    challenges, code = ask(w, pk)
    assert why(give(w, pk, challenges, wrong(code))) == "otp_invalid"
    assert why(give(w, pk, challenges, "")) == "otp_required"
    OtpChallenge.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert why(give(w, pk, challenges, code)) == "otp_expired"
    assert on_hand(w) == 2000 and InventoryTransaction.objects.filter(source_doc_id=pk).count() == 0
    OtpChallenge.objects.update(expires_at=timezone.now() + timedelta(minutes=5))
    assert give(w, pk, challenges, code).status_code == 200 and on_hand(w) == 1990
    assert give(w, pk, challenges, code).status_code == 409  # the same paper again
    other = ready(w)
    assert give(w, other, challenges, code).status_code == 400  # the same code for another paper
    assert on_hand(w) == 1990


def test_a_new_code_only_after_a_minute(org, w):
    pk = ready(w)
    ask(w, pk)
    again = w.go(pk, "otp")
    assert again.status_code == 429, again.json()


def test_a_right_code_does_not_stand_for_ever(org, w):
    pk = ready(w)
    ask(w, pk)
    info = BrIssueInfo.objects.get(document_id=pk)
    old = (timezone.now() - timedelta(minutes=6)).isoformat()
    info.otp_challenges = {**info.otp_challenges, "verified": ["incharge"], "verified_at": old}
    info.save()
    assert w.go(pk, "confirm", codes={}).status_code == 400
    info.otp_challenges = {**info.otp_challenges, "verified_at": timezone.now().isoformat()}
    info.save()
    assert w.go(pk, "confirm", codes={}).json()["stage"] == "POSTED"


def test_a_code_verified_by_one_keeper_does_not_stand_for_another(org, w):
    w.set(WHOSE, "issuer")
    pk = ready(w)
    w.go(pk, "otp")
    info = BrIssueInfo.objects.get(document_id=pk)
    info.otp_challenges = {
        **info.otp_challenges, "verified": ["issuer"], "verified_by": {"issuer": str(w.keeper.pk)},
        "verified_at": timezone.now().isoformat(),
    }  # fmt: skip
    assert services_code.still_verified(w.incharge, info.otp_challenges) == set()
    assert services_code.still_verified(w.keeper, info.otp_challenges) == {"issuer"}


def test_when_the_stock_changed_nothing_is_posted_and_the_item_is_named(org, w):
    pk = ready(w, 100)
    challenges, code = ask(w, pk)
    reservations.release_for(w.admin, org, services_out.SOURCE_TYPE, uuid.UUID(pk))  # the hold ran out
    w.store.issue(1950)  # and somebody else took the stock
    res = give(w, pk, challenges, code)
    assert res.status_code == 422 and error_code(res) == "insufficient_stock"
    assert w.store.item.name_en in res.json()["error"]["message"]
    info = BrIssueInfo.objects.get(document_id=pk)
    assert info.stage == "READY" and info.challan_no == "" and on_hand(w) == 50


# ---------------------------------------------------------------- not my instruction
def test_the_ssae_says_it_is_not_their_instruction(org, w, ssae):
    pk = ready(w, 40)
    challenges, code = ask(w, pk)
    res = send(ssae, "post", f"{URL}{pk}/deny/")
    assert res.status_code == 200 and res.json()["stage"] == "CANCELLED" and "নির্দেশ" in res.json()["note"]
    assert holds(pk) == [] and on_hand(w) == 2000
    assert give(w, pk, challenges, code).status_code == 409  # the code is worth nothing now
    assert AuditLog.objects.filter(action="br_store.direct_out.denied", object_id=pk, actor_id=w.incharge.pk).exists()
    assert Delivery.objects.filter(event_code="br.direct_out.denied", recipient=w.keeper, channel="IN_APP").exists()
    assert send(ssae, "post", f"{URL}{pk}/deny/").status_code == 409


def test_a_paper_that_waits_for_the_aen_can_be_denied_too(org, w, ssae):
    w.limit(per_issue=100)
    doc = w.create(150)
    w.go(doc["id"], "submit")
    assert send(ssae, "post", f"{URL}{doc['id']}/deny/").json()["stage"] == "CANCELLED"
    assert not ApprovalInstance.objects.filter(document_id=doc["id"], status=InstanceStatus.PENDING).exists()


def test_only_the_ssae_of_the_store_may_say_so(org, w, as_ssae):  # noqa: F811
    pk = ready(w)
    assert w.go(pk, "deny").status_code == 403  # the keeper
    assert send(client_for(holder(org, "SSAE-LKM"), org), "post", f"{URL}{pk}/deny/").status_code == 404
    assert send(client_for(w.aen, org), "post", f"{URL}{pk}/deny/").status_code in (403, 404)
    as_ssae(w.aen)
    assert send(client_for(w.incharge, org), "post", f"{URL}{pk}/deny/").status_code in (403, 404)  # on leave
    assert w.get(pk)["stage"] == "READY"
    assert send(client_for(w.aen, org), "post", f"{URL}{pk}/deny/").json()["stage"] == "CANCELLED"


def test_the_page_knows_who_is_in_charge(org, w, ssae):
    assert send(w.sk, "get", f"{URL}lookup/?office={CML}").json()["in_charge"] is False
    assert send(ssae, "get", f"{URL}lookup/?office={CML}").json()["in_charge"] is True


# ---------------------------------------------------------------- the receiver
def test_the_receiver_without_a_login_gets_an_sms_with_challan_and_items(org, w):
    pk = ready(w, 25)
    challan = w.finish(pk).json()["challan_no"]
    row = Delivery.objects.get(event_code="br.direct_out.posted", recipient_kind="REQUESTER")
    assert row.channel == "SMS" and row.recipient is None and "1711000001" in row.address
    assert bangla_digits(challan) in row.body and "২৫" in row.body


def test_the_receiver_with_a_login_gets_it_on_the_bell(org, w):
    user = User.objects.create(external_id="sub-rahim", username="rahim", display_name="Rahim")
    w.man.user = user
    w.man.save()
    w.finish(ready(w, 25))
    rows = Delivery.objects.filter(event_code="br.direct_out.posted", recipient=user)
    assert "IN_APP" in {r.channel for r in rows} and all(r.recipient_id for r in rows)


# ---------------------------------------------------------------- the real date
def test_the_real_date(org, w):
    today = timezone.localdate()
    assert w.create(1)["real_date"] == today.isoformat()
    before = send(w.sk, "post", URL, {**w.body(1), "real_date": (today - timedelta(days=2)).isoformat()}).json()
    assert before["real_date"] == (today - timedelta(days=2)).isoformat()
    changed = send(w.sk, "patch", f"{URL}{before['id']}/", {"real_date": (today - timedelta(days=1)).isoformat()})
    assert changed.json()["real_date"] == (today - timedelta(days=1)).isoformat()
    ahead = send(w.sk, "post", URL, {**w.body(1), "real_date": (today + timedelta(days=1)).isoformat()})
    assert ahead.status_code == 400 and why(ahead) == "future_date"
    assert send(w.sk, "post", URL, {**w.body(1), "real_date": "soon"}).status_code == 400


# ---------------------------------------------------------------- the daily list
def test_the_aen_and_saen_read_what_left_their_stores(org, w):
    saen, elsewhere = holder(org, "SAEN-CML"), holder(org, "SK-LKM")
    challan = w.finish(ready(w, 25)).json()["challan_no"]
    ready(w, 30)  # not issued: not in the list
    today = timezone.localdate()
    assert services_daily.send_daily_list(today - timedelta(days=1)) == 0  # nothing left the store that day
    assert services_daily.send_daily_list(today) >= 1
    rows = Delivery.objects.filter(event_code=services_daily.EVENT, channel="IN_APP")
    assert {w.aen.pk, saen.pk} <= {r.recipient_id for r in rows} and elsewhere.pk not in {r.recipient_id for r in rows}
    body = rows.get(recipient=w.aen)
    both = body.body + body.body_alt
    assert challan in both and "Rahim" in both and "২৫" in both and w.store.office.name_bn in both
    count = rows.count()
    assert services_daily.send_daily_list(today) == 0 and rows.count() == count  # not twice


def test_a_long_day_is_cut_short(org, w):
    office = w.store.office
    many = [services_daily.Out(office.pk, timezone.now(), f"ক{n}", f"a{n}") for n in range(60)]
    text = services_daily._text({office.pk: office}, many, "en")
    assert text.count("\n") == services_daily.MAX_LINES and "21 more lines" in text
