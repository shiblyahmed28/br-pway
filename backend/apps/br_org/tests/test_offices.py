"""1.1: offices mirror core org units (and warehouses for SSAE/WAY), through core services only (D-BR-003)."""

import random

import pytest

from apps.br_org import selectors, services
from apps.br_org.models import Office, OfficeLevel, OfficeStatus
from apps.br_org.seeding import SeedContext
from apps.br_org.seeds import seed_levels
from apps.br_org.tests.found import found
from apps.inventory.models import StockDocument, StockTransfer
from apps.warehouses import stock_presence
from apps.warehouses.models import OperationalStatus, Warehouse
from core.audit.models import AuditLog
from core.common.exceptions import ConflictError, ValidationFailed
from core.organizations.models import Organization, OrgUnit, OrgUnitType

pytestmark = pytest.mark.django_db


@pytest.fixture
def levels():
    services.apply_br_defaults()
    seed_levels(SeedContext("levels"))
    return {level.code: level for level in OfficeLevel.objects.all()}


def make(levels, code, parent, display, name="X", **kw):
    return services.create_office(
        level=levels[code], parent=parent, display_code=display, name_bn=f"{name} বাংলা", name_en=name, **kw
    )


@pytest.fixture
def chain(levels):
    hq = make(levels, "HQ", None, "HQ", "Rail Bhaban")
    zone = make(levels, "ZONE", hq, "E", "CE East")
    den = make(levels, "DIV", zone, "CTG", "DEN-1 Chattogram", den_number=1)
    sub = make(levels, "SUBDIV", den, "CML", "Cumilla")
    store = make(levels, "SSAEWAY", sub, "CML", "SSAE/WAY Cumilla", lat=23.46, lon=91.18, address="Cumilla")
    return {"hq": hq, "zone": zone, "den": den, "sub": sub, "store": store}


# ---- create: every level, key format, core mirrors
def test_the_five_levels_are_seeded_in_rank_order(levels):
    assert list(OfficeLevel.objects.values_list("code", flat=True)) == ["HQ", "ZONE", "DIV", "SUBDIV", "SSAEWAY"]
    assert [lv.code for lv in levels.values() if lv.is_store] == ["SSAEWAY"]


def test_keys_follow_the_prefix_rules(chain):
    assert [o.key for o in chain.values()] == ["HQ", "CE-E", "DEN1-CTG", "SUBDIV-CML", "SSAE/WAY-CML"]


def test_the_same_code_on_different_levels_gets_different_keys(chain, levels):
    other = make(levels, "SUBDIV", chain["den"], "DA", "Dhaka")
    store = make(levels, "SSAEWAY", other, "DA", "SSAE/WAY Kamalapur")
    assert (other.key, store.key) == ("SUBDIV-DA", "SSAE/WAY-DA")


def test_every_office_has_a_core_org_unit_under_its_parents_unit(chain):
    kinds = {k: o.org_unit.type for k, o in chain.items()}
    assert kinds == {
        "hq": OrgUnitType.HQ, "zone": OrgUnitType.ZONE, "den": OrgUnitType.DIVISION,
        "sub": OrgUnitType.OFFICE, "store": OrgUnitType.DEPOT,
    }  # fmt: skip
    assert chain["store"].org_unit.parent_id == chain["sub"].org_unit_id
    assert chain["hq"].org_unit.parent_id is None
    assert chain["store"].org_unit.code == "SSAEWAY-CML"  # a `/` is not allowed in warehouse codes


def test_only_the_store_level_gets_a_warehouse(chain):
    assert [k for k, o in chain.items() if o.warehouse_id] == ["store"]
    warehouse = chain["store"].warehouse
    assert warehouse.org_unit_id == chain["store"].org_unit_id
    assert warehouse.code == "SSAEWAY-CML"
    assert (warehouse.latitude, warehouse.longitude) == (23.46, 91.18) or float(warehouse.latitude) == 23.46
    assert warehouse.status == OperationalStatus.ACTIVE


def test_the_core_rows_belong_to_the_br_organization(chain):
    br = Organization.objects.get(code="BR")
    assert {o.organization_id for o in chain.values()} == {br.pk}
    assert OrgUnit.objects.filter(organization=br).count() == 5
    assert Warehouse.objects.filter(organization=br).count() == 1


def test_creating_an_office_is_audited(chain):
    assert AuditLog.objects.filter(action="br_org.office.created").count() == 5


# ---- create: validation
def test_a_duplicate_key_is_refused(chain, levels):
    with pytest.raises(ValidationFailed) as error:
        make(levels, "SUBDIV", chain["den"], "CML", "Again")
    assert error.value.details[0]["code"] == "duplicate"


def test_a_bad_code_is_refused(chain, levels):
    for bad in ("", "c m", "TOOLONGCODE123"):
        with pytest.raises(ValidationFailed):
            make(levels, "SUBDIV", chain["den"], bad, "X")


def test_a_division_without_a_number_uses_the_plain_prefix(chain, levels):
    den = make(levels, "DIV", chain["zone"], "LMH", "DEN Lalmonirhat")
    assert den.key == "DEN-LMH"
    with pytest.raises(ValidationFailed) as error:
        make(levels, "DIV", chain["zone"], "DA", "DEN Dhaka", den_number=0)
    assert error.value.details[0]["field"] == "den_number"


def test_names_are_required_in_both_languages(chain, levels):
    for en, bn in (("", "বাংলা"), ("English", " ")):
        with pytest.raises(ValidationFailed):
            services.create_office(
                level=levels["SUBDIV"], parent=chain["den"], display_code="ZZ", name_bn=bn, name_en=en
            )


def test_parent_rules(chain, levels):
    with pytest.raises(ValidationFailed):  # a store under HQ skips levels but is allowed? no: parent must be higher
        make(levels, "ZONE", chain["store"], "W", "Wrong")
    with pytest.raises(ValidationFailed):  # only the top level may have no parent
        make(levels, "ZONE", None, "W", "Orphan")


def test_status_and_geo_are_checked(chain, levels):
    with pytest.raises(ValidationFailed):
        make(levels, "SUBDIV", chain["den"], "ZZ", "X", status="CLOSED")
    with pytest.raises(ValidationFailed):
        make(levels, "SUBDIV", chain["den"], "ZZ", "X", lat=91)
    proposed = make(levels, "SUBDIV", chain["den"], "ZZ", "X", status=OfficeStatus.PROPOSED)
    assert proposed.status == OfficeStatus.PROPOSED


def test_a_failed_create_leaves_no_core_rows_behind(chain, levels):
    units = OrgUnit.objects.count()
    with pytest.raises(ValidationFailed):
        make(levels, "SUBDIV", chain["den"], "CML", "Again")
    assert OrgUnit.objects.count() == units


# ---- update
def test_update_mirrors_names_and_position_to_the_core_rows(chain):
    store = services.update_office(
        chain["store"], name_en="Cumilla (new)", name_bn="নতুন", lat=23.5, lon=91.2, phone="0123"
    )
    store.refresh_from_db()
    assert store.org_unit.name_en == "SSAE/WAY-Cumilla (new)" and store.org_unit.name_bn == "SSAE/WAY-নতুন"
    assert found(store.warehouse).name_en == "SSAE/WAY-Cumilla (new)"
    assert float(found(found(store.warehouse).latitude)) == 23.5
    assert store.phone == "0123"


def test_update_cannot_change_key_level_or_parent(chain):
    for field in ("key", "level", "parent", "display_code"):
        with pytest.raises(ValidationFailed):
            services.update_office(chain["store"], **{field: "x"})  # type: ignore[arg-type]


def test_an_edit_moves_a_store_between_proposed_and_preparing_only(chain):
    assert chain["store"].status == OfficeStatus.PREPARING  # a new store is prepared first
    assert services.update_office(chain["store"], status=OfficeStatus.PROPOSED).status == OfficeStatus.PROPOSED
    assert services.update_office(chain["store"], status=OfficeStatus.PREPARING).status == OfficeStatus.PREPARING
    for status in (OfficeStatus.LIVE, OfficeStatus.CLOSED):  # these have steps of their own
        with pytest.raises(ValidationFailed):
            services.update_office(chain["store"], status=status)


# ---- move + the trees stay identical
def unit_parent_map():
    return {u.code: (u.parent.code if u.parent else None) for u in OrgUnit.objects.select_related("parent")}


def office_parent_map():
    return {
        services.unit_code(o.key): (services.unit_code(o.parent.key) if o.parent else None)
        for o in Office.objects.select_related("parent")
    }


def test_move_reparents_the_office_and_its_org_unit(chain, levels):
    other = make(levels, "SUBDIV", chain["den"], "LKM", "Laksam")
    moved = services.move_office(chain["store"], other)
    assert moved.parent_id == other.pk
    assert moved.org_unit.parent_id == other.org_unit_id
    assert office_parent_map() == unit_parent_map()


def test_a_cycle_is_refused(chain):
    with pytest.raises(ValidationFailed) as error:
        services.move_office(chain["den"], chain["store"])
    assert error.value.details[0]["code"] == "cycle"
    with pytest.raises(ValidationFailed):
        services.move_office(chain["den"], chain["den"])


def test_a_move_to_a_lower_level_is_refused(chain):
    with pytest.raises(ValidationFailed) as error:
        services.move_office(chain["sub"], chain["store"])
    assert error.value.details[0]["code"] in {"cycle", "wrong_level"}


def test_the_office_tree_and_the_org_unit_tree_stay_identical_over_random_moves(levels):
    """Property: after any sequence of creates and legal moves the two trees are the same."""
    rng = random.Random(1101)
    hq = make(levels, "HQ", None, "HQ", "HQ")
    zones = [make(levels, "ZONE", hq, f"Z{i}", f"Zone {i}") for i in range(2)]
    divs = [make(levels, "DIV", rng.choice(zones), f"D{i}", f"Div {i}", den_number=i + 1) for i in range(3)]
    subs = [make(levels, "SUBDIV", rng.choice(divs), f"S{i}", f"Sub {i}") for i in range(4)]
    stores = [make(levels, "SSAEWAY", rng.choice(subs), f"W{i}", f"Store {i}") for i in range(6)]
    assert office_parent_map() == unit_parent_map()
    for _ in range(40):
        office, parents = rng.choice(
            [(rng.choice(stores), subs), (rng.choice(subs), divs), (rng.choice(divs), zones), (rng.choice(zones), [hq])]
        )
        services.move_office(office, rng.choice(parents))
        assert office_parent_map() == unit_parent_map()
        assert {o.key: o.parent_id for o in Office.objects.all()} == {
            o.key: (Office.objects.get(org_unit=o.org_unit).parent_id) for o in Office.objects.all()
        }


# ---- deactivate / reactivate
def test_deactivate_is_refused_while_sub_offices_are_active(chain):
    with pytest.raises(ConflictError) as error:
        services.deactivate_office(chain["sub"])
    assert error.value.code == "has_children"


def test_deactivating_a_store_closes_the_unit_and_the_warehouse(chain):
    store = services.deactivate_office(chain["store"])
    store.refresh_from_db()
    assert store.status == OfficeStatus.CLOSED
    assert not store.org_unit.is_active
    assert found(store.warehouse).status == OperationalStatus.INACTIVE
    assert services.deactivate_office(store).status == OfficeStatus.CLOSED  # twice is fine


def test_deactivate_is_refused_when_the_store_holds_stock(chain, monkeypatch):
    """Core's own answer to "does the warehouse hold stock?" decides (warehouses.stock_presence)."""

    class Holds:
        def warehouse_holds_stock(self, organization_id, warehouse_id):
            return warehouse_id == chain["store"].warehouse_id

        def location_holds_stock(self, organization_id, location_id):
            return False

    monkeypatch.setattr(stock_presence, "_presence", Holds())
    with pytest.raises(ConflictError) as error:
        services.deactivate_office(chain["store"])
    assert error.value.code == "has_stock"
    chain["store"].refresh_from_db()
    assert chain["store"].status != OfficeStatus.CLOSED
    assert chain["store"].org_unit.is_active  # nothing was half-done


def test_deactivate_is_refused_with_a_draft_document(chain):
    StockDocument.objects.create(
        organization=chain["store"].organization, kind="STOCK_IN", warehouse=chain["store"].warehouse
    )
    with pytest.raises(ConflictError) as error:
        services.deactivate_office(chain["store"])
    assert error.value.code == "has_open_documents"


def test_deactivate_is_refused_with_an_open_transfer(chain, levels):
    other_sub = make(levels, "SUBDIV", chain["den"], "LKM", "Laksam")
    other = make(levels, "SSAEWAY", other_sub, "LKM", "Laksam store")
    StockTransfer.objects.create(
        organization=chain["store"].organization, number="T-1",
        source_warehouse=other.warehouse, destination_warehouse=chain["store"].warehouse,
    )  # fmt: skip
    with pytest.raises(ConflictError) as error:
        services.deactivate_office(chain["store"])
    assert error.value.code == "has_open_documents"


def test_reactivate_needs_an_active_parent_and_restores_everything(chain):
    services.deactivate_office(chain["store"])
    services.deactivate_office(chain["sub"])
    with pytest.raises(ConflictError):
        services.reactivate_office(chain["store"])
    services.reactivate_office(chain["sub"])
    store = services.reactivate_office(chain["store"])
    store.refresh_from_db()
    assert store.status == OfficeStatus.PREPARING and store.org_unit.is_active
    assert found(store.warehouse).status == OperationalStatus.ACTIVE


def test_an_inactive_office_cannot_be_edited(chain):
    services.deactivate_office(chain["store"])
    with pytest.raises(ConflictError):
        services.update_office(chain["store"], name_en="x")


# ---- selectors
def test_office_tree_is_one_query_and_nested(chain, django_assert_num_queries):
    org_id = chain["hq"].organization_id
    with django_assert_num_queries(1):
        roots = selectors.office_tree(org_id)
    assert [r.office.key for r in roots] == ["HQ"]
    node = roots[0]
    for key in ("CE-E", "DEN1-CTG", "SUBDIV-CML", "SSAE/WAY-CML"):
        assert [c.office.key for c in node.children] == [key]
        node = node.children[0]


def test_descendants_and_office_by_key(chain):
    assert {o.key for o in selectors.descendants(chain["den"])} == {"SUBDIV-CML", "SSAE/WAY-CML"}
    assert selectors.descendants(chain["store"]) == []
    org_id = chain["hq"].organization_id
    assert found(selectors.office_by_key(org_id, "SSAE/WAY-CML")).pk == chain["store"].pk
    assert selectors.office_by_key(org_id, "NOPE") is None


def test_another_organizations_tree_is_empty(chain):
    other = Organization.objects.create(code="OTHER", name_en="Other")
    assert selectors.office_tree(other.pk) == []
    assert selectors.office_by_key(other.pk, "HQ") is None  # scope: a key of one organization is not found in another


def test_create_office_needs_the_br_organization(levels):
    Organization.objects.filter(code="BR").update(code="GONE")
    from django.core.exceptions import ImproperlyConfigured

    with pytest.raises(ImproperlyConfigured):
        make(levels, "HQ", None, "HQ", "x")


def test_the_levels_seed_step_is_idempotent(settings):
    from django.core.management import call_command

    settings.BR_DEMO_MODE = True
    call_command("seed_br_demo", "--only", "levels")
    call_command("seed_br_demo", "--only", "levels")
    assert OfficeLevel.objects.count() == 5
