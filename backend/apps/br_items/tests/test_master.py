"""3.3: the item master list and KPIs, the similar-name warning and creating an item from the screen."""

from __future__ import annotations

import pytest

from apps.br_org.tests.test_api import as_, send

from .world import build_store

pytestmark = pytest.mark.django_db

NEW = {"name_bn": "কটার পিন ৬ ইঞ্চি", "name_en": "Cotter pin", "group_code": "FAST", "pool_codes": ["IMP", "PET"]}


@pytest.fixture
def store(org):
    return build_store(org)


def test_the_list_has_the_kpis_and_the_br_attributes(org, admin, store):
    send(
        admin,
        "put",
        f"/items/{store.item.pk}/profile/",
        {"gauge": "BG", "sanction_scale_default": "40", "allowed_pool_ids": [str(store.pool("IMP").pk)]},
    )
    send(admin, "put", f"/items/{store.item.pk}/reorder-levels/", {"pool": "IMP", "level": "7"})
    data = send(admin, "get", "/items/").json()
    row = next(r for r in data["results"] if r["id"] == str(store.item.pk))
    assert row["pools"] == ["IMP"] and row["gauge"] == "BG" and row["sanction_scale_default"] == "40.000"
    assert row["reorder_default"] == "7.000" and row["docs"] == 0
    assert data["kpis"]["items"] >= 1 and data["kpis"]["with_pools"] >= 1 and data["kpis"]["with_sanction"] >= 1


def test_the_list_filters_by_pool_gauge_and_search(org, admin, store):
    send(
        admin,
        "put",
        f"/items/{store.item.pk}/profile/",
        {"gauge": "MG", "allowed_pool_ids": [str(store.pool("SAR").pk)]},
    )
    ids = lambda q: [r["id"] for r in send(admin, "get", f"/items/?{q}").json()["results"]]  # noqa: E731
    me = str(store.item.pk)
    assert me in ids("pool=SAR") and me not in ids("pool=IMP")
    assert me in ids("gauge=MG") and me not in ids("gauge=BG")
    assert me in ids(f"q={store.item.code}") and me not in ids("q=zzzz-nothing")
    assert send(admin, "get", "/items/?page_size=1").json()["count"] >= 1


def test_a_similar_name_is_found_by_clean_name_and_by_old_spelling(org, admin, store):
    send(admin, "put", f"/items/{store.item.pk}/profile/", {"legacy_names": ["ফিসপ্লেট ৭৫ পাঃ - এ"]})
    store.item.name_bn = "ফিস প্লেট ৭৫ পাঃ এ"
    store.item.save(update_fields=["name_bn"])
    same = send(admin, "get", "/items/similar/?name=ফিস প্লেট ৭৫ পাঃ - এ").json()
    assert [h["code"] for h in same] == [store.item.code] and same[0]["match"] == "same"
    assert send(admin, "get", "/items/similar/?name=কোনো নতুন নাম").json() == []
    assert send(admin, "get", "/items/similar/").json() == []


def test_an_item_is_created_with_profile_and_pools_and_a_duplicate_needs_confirmation(org, admin, store):
    res = send(admin, "post", "/items/", NEW)
    assert res.status_code == 201, res.content
    made = res.json()
    assert (
        made["code"].startswith("PW-FAST-")
        and sorted(made["pools"]) == ["IMP", "PET"]
        and made["name_bn"] == NEW["name_bn"]
    )
    again = send(admin, "post", "/items/", NEW)
    assert again.status_code == 400 and again.json()["error"]["details"][0]["code"] == "similar_item"
    forced = send(admin, "post", "/items/", {**NEW, "confirm_similar": True})
    assert forced.status_code == 201 and forced.json()["id"] != made["id"]


def test_a_new_item_needs_a_name_and_a_pool(org, admin, store):
    assert send(admin, "post", "/items/", {**NEW, "pool_codes": []}).status_code == 400
    assert send(admin, "post", "/items/", {**NEW, "name_bn": "  "}).status_code == 400
    assert send(admin, "post", "/items/", {"name_en": "x"}).status_code == 400


def test_only_an_organization_wide_manager_creates_items(org, store):
    sk = as_(org, "SK-CML")
    assert send(sk, "post", "/items/", NEW).status_code == 403
    assert send(sk, "get", "/items/").status_code == 200


def test_a_bad_paging_number_is_a_400_not_a_500(org, admin, store):
    assert send(admin, "get", "/items/?page=abc").status_code == 400
    assert send(admin, "get", "/items/?page_size=x").status_code == 400
    assert send(admin, "get", "/opening/SSAE/WAY-CML/grid/?page=abc").status_code == 400
    assert send(admin, "get", "/items/?page=0&page_size=9999").status_code == 200


def test_an_item_with_an_unknown_pool_unit_or_group_is_a_400_not_a_500(org, admin, store):
    for bad in ({"pool_codes": ["ZZZ"]}, {"unit_code": "NOPE"}, {"group_code": "NOPE"}):
        assert send(admin, "post", "/items/", {**NEW, "name_bn": "নতুন আইটেম ক", **bad}).status_code == 400, bad
    lower = send(admin, "post", "/items/", {**NEW, "name_bn": "নতুন আইটেম খ", "pool_codes": ["imp"]})
    assert lower.status_code == 201 and lower.json()["pools"] == ["IMP"]


def test_the_item_master_needs_an_organization_wide_role_not_only_the_permission(org, store):
    """3.2 note / D-BR-066: `br.items.manage` over one sub-division is refused with `scope_too_narrow`; an
    organization-wide holder (the HQ store cell, the admin) makes items. No core item permission is involved."""
    from apps.br_org.tests.test_api import manager_of

    narrow = manager_of(org, "SUBDIV-CML", "br.items.manage")
    res = send(narrow, "post", "/items/", NEW)
    assert res.status_code == 403 and res.json()["error"]["code"] == "scope_too_narrow"
