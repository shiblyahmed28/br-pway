"""3.2: the clean-up batch (services), the fixture, the command and the seed step."""

from __future__ import annotations

import json
from io import BytesIO, StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from openpyxl import load_workbook

from apps.br_items import selectors, services
from apps.br_items import services_cleanup as cleanup
from apps.br_items.models import BatchStatus, BrItemProfile, CleanupGroup, CleanupRow, Decision
from apps.br_org.tests.found import found
from apps.inventory.models import ItemPool
from apps.masterdata.models import Item
from core.accounts.models import User
from core.common.exceptions import ConflictError, NotFoundError, ValidationFailed

pytestmark = pytest.mark.django_db
DATA = Path(__file__).resolve().parents[1] / "data" / "items-526-raw.tsv"
DOCS_FILE = Path(__file__).resolve().parents[4] / "docs" / "data" / "items-526-raw.tsv"
HEADER = "slno\tItem\tcategories\tsubcategories\n"


@pytest.fixture
def actor(org):
    user, _ = User.objects.get_or_create(
        keycloak_sub="sub-clean-boss", defaults={"username": "clean-boss", "is_super_admin": True}
    )
    from core.rbac.tests.helpers import make_member_once

    make_member_once(user, org)
    services.ensure_masters(user, org)
    return user


def profile(item):
    return BrItemProfile.objects.get(item=item)


def rows_of(text: str):
    return cleanup.parse_tsv(HEADER + text)


SMALL = (
    "1\tফিস প্লেট ৭৫ পাঃ -এ\tইমপ্রেস স্টক\t(New)\n"
    "2\tফিসপ্লেট ৭৫ পাঃ এ\tপেটি ষ্টক\t(S/H)\n"
    "3\tফিস প্লেট ৭৫ পাঃ - এ\tএস এ রির্টান ষ্টক\t[NULL]\n"
    "4\tরেল ৯০ পাঃ -এ\tকনজিউমেবল ষ্টক\t(U/S)\n"
    "5\tকেরোসিন তেল\tঅন্য স্টক\t(New)\n"
)


def test_the_packaged_raw_file_equals_docs_data():
    if not DOCS_FILE.is_file():
        pytest.skip("docs are not mounted in this environment")
    assert DOCS_FILE.read_bytes() == DATA.read_bytes()


def test_the_report_of_the_real_file_counts_rows_groups_and_flags(org, actor):
    batch = cleanup.build_batch(actor, org, cleanup.parse_tsv(DATA.read_text(encoding="utf-8")), DATA.name)
    report = cleanup.report(batch)
    assert report["raw_rows"] == 526
    assert report["groups"] == 335 == report["new_items"]
    assert report["flagged_rows"] == 30  # the 31 [NULL] conditions, less one whose name says its condition
    assert CleanupRow.objects.filter(batch=batch).count() == 526
    assert (
        batch.status == BatchStatus.DRAFT
        and not Item.objects.filter(organization=org, name_bn__contains="ফিস").exists()
    )


def test_rows_with_the_same_normal_name_become_one_group_with_the_union_of_pools(org, actor):
    batch = cleanup.build_batch(actor, org, rows_of(SMALL), "small.tsv")
    fish = CleanupGroup.objects.get(batch=batch, key="ফিস প্লেট ৭৫ পাঃ এ")
    assert fish.pool_codes == ["IMP", "SAR", "PET"] and fish.rows.count() == 3
    assert fish.flagged and fish.flag_reasons == ["null_condition"] and fish.rail_section == "75A"
    assert CleanupRow.objects.get(batch=batch, line_no=3).grade_code == "NEW"
    assert CleanupRow.objects.get(batch=batch, line_no=2).grade_code == "SH"
    oil = CleanupGroup.objects.get(batch=batch, key="কেরোসিন তেল")
    assert oil.pool_codes == [] and oil.flag_reasons == ["unknown_pool"] and oil.unit_code == "LITRE"


def test_nothing_is_imported_without_approval_and_a_group_without_a_pool_blocks_it(org, actor):
    batch = cleanup.build_batch(actor, org, rows_of(SMALL), "small.tsv")
    assert not Item.objects.filter(organization=org, name_bn__startswith="ফিস").exists()
    with pytest.raises(ValidationFailed) as refused:
        cleanup.approve_batch(actor, org, batch.pk)
    assert refused.value.details[0]["code"] == "no_pool"
    assert not Item.objects.filter(organization=org, name_bn__startswith="ফিস").exists()  # all or nothing


def test_an_approved_batch_creates_items_with_profiles_and_allowed_pools(org, actor):
    batch = cleanup.build_batch(actor, org, rows_of(SMALL), "small.tsv")
    oil = CleanupGroup.objects.get(batch=batch, key="কেরোসিন তেল")
    cleanup.update_group(actor, org, batch.pk, oil.pk, {"pool_codes": ["CON"], "name_en": "Kerosene oil"})
    done = cleanup.approve_batch(actor, org, batch.pk)
    assert done.status == BatchStatus.APPROVED and done.approved_by == actor
    assert (
        done.report["items_created"] == 3 and done.report["pools_set"] == 7
    )  # 3 + 2 + 2: S A Return is added (D-BR-100)
    fish = Item.objects.get(organization=org, name_bn="ফিস প্লেট ৭৫ পাঃ এ")
    assert fish.code.startswith("PW-FISH-") and profile(fish).rail_section == "75A"
    assert set(ItemPool.objects.filter(item=fish).values_list("pool__code", flat=True)) == {"IMP", "SAR", "PET"}
    assert profile(fish).legacy_names == [
        "ফিস প্লেট ৭৫ পাঃ -এ",
        "ফিসপ্লেট ৭৫ পাঃ এ",
        "ফিস প্লেট ৭৫ পাঃ - এ",
    ]
    rail = Item.objects.get(organization=org, name_bn="রেল ৯০ পাঃ এ")
    assert rail.base_uom.code == "FT" and rail.code.startswith("PW-RAIL-")
    assert Item.objects.get(organization=org, name_bn="কেরোসিন তেল").name_en == "Kerosene oil"
    assert CleanupGroup.objects.get(batch=batch, key=rail.name_bn).item_id == rail.pk


def test_an_imported_item_can_come_back_as_recovered_material(org, actor):
    """The clips were found in Petty stock only, so the old ones could not be received back (D-BR-100)."""
    batch = cleanup.build_batch(actor, org, rows_of(SMALL.splitlines(True)[1]), "one.tsv")
    cleanup.approve_batch(actor, org, batch.pk)
    item = found(batch.groups.get().item)

    def pools() -> set[str]:
        return set(ItemPool.objects.filter(item=item).values_list("pool__code", flat=True))

    assert pools() == {"PET", "SAR"}
    ItemPool.objects.filter(item=item, pool__code="SAR").delete()  # as imported before
    items = Item.objects.filter(pk=item.pk)
    assert cleanup.allow_recovered(actor, org, items) == 1 and pools() == {"PET", "SAR"}
    assert cleanup.allow_recovered(actor, org, items) == 0
    ItemPool.objects.filter(item=item).delete()  # no list means every category, and stays so
    assert cleanup.allow_recovered(actor, org, items) == 0 and pools() == set()


def test_an_approved_batch_cannot_be_changed_or_approved_again(org, actor):
    batch = cleanup.build_batch(actor, org, rows_of(SMALL.splitlines(True)[0]), "one.tsv")
    cleanup.approve_batch(actor, org, batch.pk)
    group = batch.groups.get()
    with pytest.raises(ConflictError):
        cleanup.update_group(actor, org, batch.pk, group.pk, {"decision": "SKIP"})
    with pytest.raises(ConflictError):
        cleanup.approve_batch(actor, org, batch.pk)


def test_skip_leaves_a_group_out_and_merge_adds_pools_to_an_existing_item(org, actor):
    first = cleanup.build_batch(actor, org, rows_of("1\tরেল ৯০ পাঃ এ\tইমপ্রেস স্টক\t(New)\n"), "a.tsv")
    cleanup.approve_batch(actor, org, first.pk)
    existing = Item.objects.get(organization=org, name_bn="রেল ৯০ পাঃ এ")
    second = cleanup.build_batch(
        actor, org, rows_of("1\tরেল ৯০ পাঃ -এ\tপেটি ষ্টক\t(New)\n2\tফগ সিগন্যাল\tপেটি ষ্টক\t(New)\n"), "b.tsv"
    )
    merge = second.groups.get(key="রেল ৯০ পাঃ এ")
    assert merge.decision == Decision.MERGE and merge.merge_item_id == existing.pk  # suggested: the name exists
    skip = second.groups.get(key="ফগ সিগন্যাল")
    cleanup.update_group(actor, org, second.pk, skip.pk, {"decision": "SKIP"})
    done = cleanup.approve_batch(actor, org, second.pk)
    assert (done.report["items_created"], done.report["items_merged"], done.report["skipped"]) == (0, 1, 1)
    assert set(ItemPool.objects.filter(item=existing).values_list("pool__code", flat=True)) == {"IMP", "PET", "SAR"}
    assert "রেল ৯০ পাঃ -এ" in profile(existing).legacy_names
    assert not Item.objects.filter(organization=org, name_bn="ফগ সিগন্যাল").exists()


def test_group_edits_are_checked(org, actor):
    batch = cleanup.build_batch(actor, org, rows_of(SMALL), "small.tsv")
    group = batch.groups.get(key="রেল ৯০ পাঃ এ")
    for bad in ({"pool_codes": ["XXX"]}, {"unit_code": "NOPE"}, {"name_bn": " "}, {"decision": "MERGE"}):
        with pytest.raises(ValidationFailed):
            cleanup.update_group(actor, org, batch.pk, group.pk, bad)
    import uuid

    with pytest.raises(NotFoundError):
        cleanup.update_group(actor, org, batch.pk, uuid.uuid4(), {"decision": "SKIP"})
    with pytest.raises(NotFoundError):
        cleanup.update_group(actor, org, batch.pk, group.pk, {"merge_item": uuid.uuid4(), "decision": "MERGE"})


def test_any_item_can_be_the_merge_target_if_it_is_counted_in_the_same_unit(org, actor):
    """3.2 / D-BR-074: a picked target other than the suggestion is accepted; one in another unit is refused."""
    first = cleanup.build_batch(actor, org, rows_of("1\tরেল ৯০ পাঃ এ\tইমপ্রেস স্টক\t(New)\n"), "a.tsv")
    cleanup.approve_batch(actor, org, first.pk)
    rail = Item.objects.get(organization=org, name_bn="রেল ৯০ পাঃ এ")  # counted in feet
    batch = cleanup.build_batch(actor, org, rows_of("1\tরেল ৯২ পাঃ এ\tপেটি ষ্টক\t(New)\n"), "b.tsv")
    group = batch.groups.get(key="রেল ৯২ পাঃ এ")
    assert group.decision == Decision.NEW and group.unit_code == rail.base_uom.code
    cleanup.update_group(actor, org, batch.pk, group.pk, {"merge_item": rail.pk, "decision": "MERGE"})
    assert batch.groups.get(pk=group.pk).merge_item_id == rail.pk
    cleanup.update_group(actor, org, batch.pk, group.pk, {"decision": "NEW", "unit_code": "NOS"})
    with pytest.raises(ValidationFailed) as refused:
        cleanup.update_group(actor, org, batch.pk, group.pk, {"merge_item": rail.pk, "decision": "MERGE"})
    assert "unit_mismatch" in str(refused.value.details)


def test_the_mapping_sheet_has_every_source_line(org, actor):
    batch = cleanup.build_batch(actor, org, rows_of(SMALL), "small.tsv")
    sheet = load_workbook(BytesIO(cleanup.export_mapping(batch))).active
    assert sheet.max_row == 6 and sheet["E2"].value == "ফিস প্লেট ৭৫ পাঃ এ" and sheet["F2"].value == "IMP"


def test_the_fixture_from_the_rules_and_from_an_approved_batch(org, actor):
    suggested = cleanup.fixture_from_rows(rows_of(SMALL), "small.tsv")
    assert suggested["approved"] is False and len(suggested["items"]) == 3
    batch = cleanup.build_batch(actor, org, rows_of(SMALL.splitlines(True)[0]), "one.tsv")
    with pytest.raises(ConflictError):
        cleanup.fixture_from_batch(batch)
    batch = cleanup.approve_batch(actor, org, batch.pk)
    assert cleanup.fixture_from_batch(batch)["approved"] is True


def test_the_packaged_fixture_matches_the_raw_file_and_imports_once(org, actor):
    packaged = json.loads(
        (Path(services.__file__).parent / "fixtures" / "items_clean.json").read_text(encoding="utf-8")
    )
    assert packaged == cleanup.fixture_from_rows(cleanup.parse_tsv(DATA.read_text(encoding="utf-8")), DATA.name)
    first = cleanup.import_fixture(actor, org, {"items": packaged["items"][:5]})
    assert len(first) == 5
    assert cleanup.import_fixture(actor, org, {"items": packaged["items"][:5]}) == []  # found by name: left alone


def test_the_commands_write_a_report_a_sheet_and_a_fixture(org, actor, tmp_path):
    out = StringIO()
    call_command("item_cleanup", file=str(DATA), export=str(tmp_path / "map.xlsx"), stdout=out)
    assert (
        "raw_rows: 526" in out.getvalue()
        and "groups: 335" in out.getvalue()
        and (tmp_path / "map.xlsx").stat().st_size > 0
    )
    call_command("export_clean_items", file=str(DATA), out=str(tmp_path / "items.json"), stdout=StringIO())
    assert len(json.loads((tmp_path / "items.json").read_text(encoding="utf-8"))["items"]) == 335


def test_the_seed_step_runs_twice_and_the_second_run_creates_nothing(org, actor, settings):
    from apps.br_org import seeding

    settings.BR_SEED_ITEMS = True

    first = seeding.run(only="items_clean")
    assert first[0].created == 335
    again = seeding.run(only="items_clean")
    assert again[0].created == 0


def test_an_unapproved_item_list_is_refused_outside_the_demo_seed(org):
    from core.common.exceptions import ConflictError

    actor = found(User.objects.filter(is_super_admin=True).first())
    spec = {"approved": False, "items": []}
    with pytest.raises(ConflictError):
        cleanup.import_fixture(actor, org, spec)
    assert cleanup.import_fixture(actor, org, spec, demo=True) == []  # D-BR-048 (6)


def test_a_row_without_a_serial_number_never_takes_the_number_of_another_row():
    rows = cleanup.parse_tsv("slno\tItem\tc\ts\n5\tA\tx\ty\t\n-\tB\tx\ty\n6\tC\tx\ty\n")
    assert [r.line_no for r in rows] == [5, 1_000_002, 6]


def test_the_look_alikes_of_a_batch_ignore_what_is_left_out(org, actor):
    text = "1\tস্লাইড চেয়ার ৭৫ পাঃ এ\tইমপ্রেস স্টক\t(New)\n2\tস্লইড চেয়ার ৭৫ পাঃ এ\tইমপ্রেস স্টক\t(New)\n"
    batch = cleanup.build_batch(actor, org, rows_of(text), "alike.tsv")
    names = set(CleanupGroup.objects.filter(batch=batch).values_list("name_bn", flat=True))
    assert set(selectors.similar_groups(batch)) == names and len(names) == 2
    CleanupGroup.objects.filter(batch=batch, name_bn__startswith="স্লইড").update(decision="SKIP")
    assert selectors.similar_groups(batch) == {}
