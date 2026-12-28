"""11.3: the master settings. The rows equal the table in docs/WORKFLOW.md; only the Admin changes them, with a reason;
a store's own value wins; the history answers what counted at a moment; a waiting paper keeps its rules."""

from __future__ import annotations

import fnmatch
import re
from datetime import timedelta
from pathlib import Path

import pytest
from django.utils import timezone

from apps.br_items.tests.world import build_store
from apps.br_org.master_rows import GROUPS
from apps.br_org.models import Office
from apps.br_org.rules import setting
from apps.br_org.tests.test_api import admin, as_, error_code, manager_of, send  # noqa: F401
from apps.br_store.models import OfficeEnforcement
from core.audit.models import AuditLog
from core.common.exceptions import ValidationFailed
from core.settings_registry import registry
from core.settings_registry import services as settings_services
from core.settings_registry.models import SettingChange, SettingValue
from core.settings_registry.registry import Level

pytestmark = pytest.mark.django_db

ROOT = Path(__file__).resolve().parents[3]
DOCS = next((p for p in (Path("/docs"), ROOT.parent / "docs") if (p / "WORKFLOW.md").exists()), None)
CML, LKM = "SSAE/WAY-CML", "SSAE/WAY-LKM"
BASE = "/settings/"
AMOUNT = "br.pr.ce_threshold"
INCHARGE = "br.enforce.incharge_req_issue"


def table() -> list[tuple[str, str, str, bool]]:
    """(group, name, default, per store) of every row of "Master settings"."""
    assert DOCS is not None, "docs/ is not mounted"
    text = (DOCS / "WORKFLOW.md").read_text(encoding="utf-8").split("## Master settings")[1].split("\n**How")[0]
    rows, group = [], ""
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 3 or cells[0] in ("Setting", "---"):
            continue
        if cells[0].startswith("**"):
            group = cells[0].strip("*")
        else:
            rows.append((group, cells[0], cells[1], cells[2] == "Yes"))
    return rows


def store(org, key=CML) -> Office:
    return Office.objects.get(organization=org, key=key)


def put(client, key, value, **more):
    return send(client, "put", f"{BASE}{key}/", {"value": value, "reason": "BR asked for it", **more})


# ---------------------------------------------------------------- the table
def test_the_api_lists_the_table_of_the_workflow_document(org, admin):  # noqa: F811
    body = send(admin, "get", BASE).json()
    listed = [(g["name_en"], r["name_en"], r["default_en"], r["per_store"]) for g in body for r in g["rows"]]
    assert len(listed) > 30 and listed == table()


def test_every_row_has_its_words_and_real_settings():
    groups = {code for code, _, _ in GROUPS}
    for row in registry.master_rows():
        assert row.group in groups
        for text in (row.name_bn, row.says_en, row.says_bn, row.default_bn):
            assert text.strip(), row.code
        for key in row.keys:
            assert (Level.WAREHOUSE in registry.definition(key).levels) == row.per_store, key


def test_a_default_that_the_table_names_is_the_default_of_the_setting():
    said = {
        "br.enforce.incharge_req_issue": True, "br.approval.direct_out": "above_limit", "br.approver.subdiv": "either",
        "br.approval.den_large_excess": False, AMOUNT: 2_000_000, "br.enforce.inspection_transfer": False,
        "br.approval.reminder_days": 1, "br.approval.den_after_days": 3, "br.sanction.new": 65, "br.sanction.sh": 60,
        "br.sanction.us": 50, "br.otp.direct_out_enabled": True, "br.otp.req_collect_enabled": True,
        "br.login.phone_days": 30, "br.login.web_otp": "every_login", "br.login.browser_days": 30,
        "br.entry.late_reason_days": 3, "br.return.draft_day": 1, "br.return.due_day": 20,
        "br.return.reminder_days_before": 5, "br.return.recipients": ["division", "hq", "sub_division", "zone"],
        "br.chain.return_reopen": "division", "br.store.name_format": "SSAE/WAY-{name}",
        "br.transfer.order_text_bn": "", "br.challan.qr": True, "br.mobile.show_qty": False,
        "br.app.oldest_version": "", "br.summary.enabled": True, "br.summary.day": 5,
    }  # fmt: skip
    said |= {k: True for row in registry.master_rows() if row.code == "stock_in_approval" for k in row.keys}
    assert {key: registry.definition(key).default for key in said} == said
    # "As in this plan" names no value; the two below change with the step that builds them
    plan = {k for row in registry.master_rows() if row.code == "approval_steps" for k in row.keys}
    waiting = {
        "br.otp.channel",  # e-mail until codes can really go by SMS: TODO(CO-227)
        "br.otp.direct_out_recipient",  # the issuer until the stock-out code goes to the SSAE: TODO(CO-228)
    }
    assert {k for row in registry.master_rows() for k in row.keys} == set(said) | plan | waiting


# ---------------------------------------------------------------- who, and why
@pytest.mark.parametrize("role", ["SK-CML", "SSAE-CML", "AEN-CML", "DEN1-CTG", "CE-E", "ADG-INFRA-HQ", "DG-HQ"])
def test_nobody_but_the_admin_changes_a_setting(org, role):
    client = as_(org, role)
    assert put(client, AMOUNT, 1).status_code == 403
    assert put(client, INCHARGE, False, office=CML).status_code == 403
    assert send(client, "put", "/store-settings/overrides/", {"office": CML, "txn_type": "opening"}).status_code == 403
    assert client.put(f"/api/v1/settings/{AMOUNT}/", {"value": 1, "reason": "x"}, format="json").status_code == 403
    assert send(client, "get", BASE).status_code == 403
    assert not SettingValue.objects.filter(key__in=(AMOUNT, INCHARGE)).exists()


def test_the_right_for_some_offices_only_changes_nothing(org):
    narrow = manager_of(org, "DEN1-CTG", "br.settings.manage")  # what a DEN of the first build held
    for res in (put(narrow, INCHARGE, False, office=CML), send(narrow, "get", BASE)):
        assert res.status_code == 403 and error_code(res) == "scope_too_narrow"


def test_a_change_needs_a_reason_and_keeps_old_new_person_and_time(org, admin):  # noqa: F811
    for reason in ("", "   "):
        res = put(admin, AMOUNT, 500, reason=reason)
        assert res.status_code == 400 and res.json()["error"]["details"][0]["field"] == "reason"
    assert put(admin, AMOUNT, 500, reason="x" * 301).status_code == 400
    assert put(admin, AMOUNT, 500, reason="First").status_code == 200
    assert put(admin, AMOUNT, 700, reason="Second").status_code == 200
    rows = send(admin, "get", f"{BASE}{AMOUNT}/").json()
    assert [(r["old"], r["new"], r["reason"], r["office"]) for r in rows] == [
        (500, 700, "Second", None), (None, 500, "First", None),
    ]  # fmt: skip
    assert all(r["by"] and r["at"] for r in rows)
    entry = AuditLog.objects.filter(action="settings.value.changed").order_by("-at").first()
    assert entry is not None and entry.changes["reason"] == "Second"


def test_saving_the_same_value_again_writes_nothing(org, admin):  # noqa: F811
    put(admin, AMOUNT, 500)
    put(admin, AMOUNT, 500)
    assert SettingChange.objects.filter(key=AMOUNT).count() == 1


def test_wrong_input_is_refused(org, admin):  # noqa: F811
    assert put(admin, AMOUNT, "many").status_code == 400
    assert put(admin, AMOUNT, 1, office=CML).status_code == 400  # the same for every store
    assert put(admin, INCHARGE, True, office="SSAE/WAY-NONE").status_code == 404
    assert put(admin, INCHARGE, True, office="DEN1-CTG").status_code == 404  # not a store
    assert put(admin, "files.max_upload_mb", 5).status_code == 404  # no row of the table
    assert put(admin, "no.such_key", 5).status_code == 404
    assert send(admin, "get", f"{BASE}no.such_key/").status_code == 404


# ---------------------------------------------------------------- store value, general value, default
def test_the_store_value_wins_then_the_general_one_then_the_default(org, admin):  # noqa: F811
    cml, lkm = store(org), store(org, LKM)
    assert setting(INCHARGE, cml) is True
    put(admin, INCHARGE, False)
    assert (setting(INCHARGE), setting(INCHARGE, cml), setting(INCHARGE, lkm)) == (False, False, False)
    body = put(admin, INCHARGE, True, office=CML).json()
    assert (setting(INCHARGE), setting(INCHARGE, cml), setting(INCHARGE, lkm)) == (False, True, False)
    assert body == send(admin, "get", BASE).json()
    put(admin, INCHARGE, None, office=CML)  # follows the general rule again
    assert setting(INCHARGE, cml) is False
    put(admin, INCHARGE, None)
    assert setting(INCHARGE, cml) is True


def test_the_list_names_the_stores_that_differ(org, admin):  # noqa: F811
    put(admin, "br.approver.subdiv", "aen", office=LKM)
    rows = {r["code"]: r for g in send(admin, "get", BASE).json() for r in g["rows"]}
    shown = rows["subdivision_approver"]["settings"][0]
    assert shown["value"] == "either" and shown["stores"] == [{"office": LKM, "value": "aen"}]


def test_the_value_of_a_past_moment(org, admin):  # noqa: F811
    cml = store(org)
    put(admin, INCHARGE, False, reason="1")
    put(admin, INCHARGE, True, reason="2", office=CML)
    now = timezone.now()
    first, second = SettingChange.objects.filter(key=INCHARGE).order_by("created_at", "id")
    SettingChange.objects.filter(pk=first.pk).update(created_at=now - timedelta(days=10))
    SettingChange.objects.filter(pk=second.pk).update(created_at=now - timedelta(days=5))
    at = [setting(INCHARGE, cml, now - timedelta(days=d)) for d in (20, 7, 1)]
    assert at == [True, False, True]  # the default, the general value, the store's own
    assert setting(INCHARGE, at=now - timedelta(days=1)) is False
    assert setting(AMOUNT, at=now - timedelta(days=99)) == 2_000_000


# ---------------------------------------------------------------- the old table
def test_the_old_answers_of_a_store_are_copied_and_kept(org):
    from importlib import import_module

    from django.apps import apps

    cml, lkm = store(org), store(org, LKM)
    OfficeEnforcement.objects.create(
        organization=org, office=cml, txn_type="req_issue", incharge_required=False, reason="one person"
    )
    OfficeEnforcement.objects.create(
        organization=org, office=lkm, txn_type="transfer_receive", inspection_required=True
    )
    copy = import_module("apps.br_store.migrations.0014_store_answers_to_settings").copy
    copy(apps, None)
    copy(apps, None)  # again: nothing more
    settings_services._changed()
    assert setting(INCHARGE, cml) is False and setting(INCHARGE, lkm) is True
    assert setting("br.enforce.inspection_transfer", lkm) is True
    assert SettingChange.objects.get(key=INCHARGE).reason == "one person"
    copied = SettingChange.objects.filter(warehouse_id__in=(cml.warehouse_id, lkm.warehouse_id))
    assert copied.count() == 2 and OfficeEnforcement.objects.count() == 2


# ---------------------------------------------------------------- a paper in progress keeps its rules
def test_a_paper_sent_before_a_change_finishes_under_the_old_rule(org):
    from apps.br_org import approvals
    from apps.workflow.registry import ResolveContext
    from apps.workflow.services import engine

    world = build_store(org)
    kind = engine._kind("br_opening")
    warehouse_id = world.office.warehouse_id
    assert warehouse_id is not None
    rules = engine._rules_now(org, kind, warehouse_id)
    assert rules["br.approver.subdiv"] == "either"
    settings_services.set_value(None, "br.approver.subdiv", "saen", organization=org)
    old = ResolveContext(org, "br_opening", None, warehouse_id, None, None, rules)
    new = ResolveContext(org, "br_opening", None, warehouse_id, None, None)
    from apps.br_org.tests.test_scope import holder

    aen, saen = holder(org, "AEN-CML"), holder(org, "SAEN-CML")
    assert {aen.pk, saen.pk} <= set(approvals.sub_division(old))
    now = set(approvals.sub_division(new))
    assert saen.pk in now and aen.pk not in now


# ---------------------------------------------------------------- every setting is proven both ways
# What a later step builds. Its CO row has that step as target; the step removes the line here.
WAITING = {
    "br.approval.reminder_days": "13.1",  # TODO(CO-229)
    "br.approval.den_after_days": "13.1",  # TODO(CO-229)
    "br.approval.den_large_excess": "13.2",  # TODO(CO-230)
    "br.approval.direct_out": "13.3",  # TODO(CO-228)
    "br.approval.in_*": "13.5",  # TODO(CO-231)
    "br.approval.direct_in": "13.5",  # TODO(CO-231)
    "br.entry.late_reason_days": "13.5",  # TODO(CO-231)
    "br.enforce.incharge_req_issue": "13.4",  # TODO(CO-232)
    "br.sanction.*": "14.3",  # TODO(CO-233)
    "br.return.recipients": "14.4",  # TODO(CO-234)
    "br.login.*": "12.1",  # TODO(CO-227)
    "br.store.name_format": "12.3",  # TODO(CO-235)
    "br.challan.qr": "14.2",  # TODO(CO-236)
    "br.app.oldest_version": "18.8",  # TODO(CO-237)
    "br.summary.*": "17.4",  # TODO(CO-238)
}
MARK = re.compile(r"pytest\.mark\.setting\(([^)]*)\)")


def proven() -> set[str]:
    """The names in `@pytest.mark.setting("key", ...)`: the test turns that setting both ways."""
    found: set[str] = set()
    for folder in ("apps", "core", "tests"):
        for path in (ROOT / folder).rglob("test_*.py"):
            for names in MARK.findall(path.read_text(encoding="utf-8")):
                found.update(re.findall(r'"([^"]+)"', names))
    return found


def test_every_setting_is_turned_both_ways_by_a_test_or_waits_for_a_step():
    marks = proven() - {"key"}
    keys = [d.key for d in registry.definitions()]
    covered = {k for k in keys if any(fnmatch.fnmatch(k, m) for m in marks)}
    waiting = {k for k in keys if any(fnmatch.fnmatch(k, m) for m in WAITING)}
    assert sorted(set(keys) - covered - waiting) == [], "no test turns these settings both ways"
    assert sorted(covered & waiting) == [], "built now: take it out of WAITING and close its CO row"
    assert sorted(m for m in {*marks, *WAITING} if not fnmatch.filter(keys, m)) == [], "no such setting"


def test_a_row_waits_exactly_for_the_step_of_its_settings():
    for row in registry.master_rows():
        steps = {step for k in row.keys for m, step in WAITING.items() if fnmatch.fnmatch(k, m)}
        if steps:
            assert steps == {row.built_in}, row.code


def test_the_rules_that_never_bend_are_no_settings(org):
    for key in ("workflow.allow_self_approval", "inventory.allow_negative_stock", "br.return.lock_on_submit"):
        assert not registry.is_registered(key)
    with pytest.raises(ValidationFailed):
        settings_services.need_reason("")


def test_an_install_that_ran_takes_the_settings_right_away_from_the_den(org):
    """BUG-209: the DEN roles of an older install kept the right, so the menu showed a page that refuses them."""
    from importlib import import_module

    from django.apps import apps

    from apps.br_org.models import OfficeRoleTemplate
    from core.rbac.models import Permission, Role, RolePermission

    right = Permission.objects.get(code="br.settings.manage")
    den, admin_role = Role.objects.get(organization=org, code="DEN1-CTG"), Role.objects.get(code="BR-ADMIN")
    RolePermission.objects.create(role=den, permission=right)
    template = OfficeRoleTemplate.objects.get(post="DEN")
    others = list(template.permissions)
    OfficeRoleTemplate.objects.filter(pk=template.pk).update(permissions=[*others, right.code])
    before = set(den.permissions.values_list("code", flat=True)) - {right.code}
    take_away = import_module("apps.br_org.migrations.0008_den_without_settings").take_away
    take_away(apps, None)
    take_away(apps, None)  # again: nothing more
    assert set(den.permissions.values_list("code", flat=True)) == before and before
    template.refresh_from_db()
    assert template.permissions == others
    assert admin_role.permissions.filter(code=right.code).exists()
