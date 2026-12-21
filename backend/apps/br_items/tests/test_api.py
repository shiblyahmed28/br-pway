"""3.1: the item profile, office settings and reorder level endpoints, with the office scope tests."""

from __future__ import annotations

import pytest

from apps.br_org.tests.test_api import as_, error_code, manager_of, send

from .world import build_store

pytestmark = pytest.mark.django_db


@pytest.fixture
def store(org):
    return build_store(org)


def path(store, what):
    return f"/items/{store.item.pk}/{what}/"


def test_an_admin_saves_and_reads_the_profile_with_allowed_pools(org, admin, store):
    imp, sar = store.pool("IMP"), store.pool("SAR")
    body = {
        "gauge": "BG",
        "rail_section": "60R",
        "sanction_scale_default": "500",
        "allowed_pool_ids": [str(imp.pk), str(sar.pk)],
    }
    res = send(admin, "put", path(store, "profile"), body)
    assert res.status_code == 200, res.content
    data = send(admin, "get", path(store, "profile")).json()
    assert data["gauge"] == "BG" and data["rail_section"] == "60R" and data["sanction_scale_default"] == "500.000"
    assert set(data["allowed_pool_ids"]) == {str(imp.pk), str(sar.pk)}


def test_an_unknown_item_or_a_bad_value_is_refused(org, admin, store):
    import uuid

    assert send(admin, "get", f"/items/{uuid.uuid4()}/profile/").status_code == 404
    assert send(admin, "put", path(store, "profile"), {"gauge": "XX"}).status_code == 400
    assert send(admin, "put", path(store, "profile"), {"sanction_scale_default": "-1"}).status_code == 400


def test_a_member_without_the_permission_can_read_but_not_change(org, store):
    sk = as_(org, "SK-CML")
    assert send(sk, "get", path(store, "profile")).status_code == 200
    assert send(sk, "put", path(store, "profile"), {"gauge": "MG"}).status_code == 403
    assert send(sk, "put", path(store, "reorder-levels"), {"pool": "IMP", "level": "5"}).status_code == 403


def test_a_narrow_manager_cannot_change_the_item_wide_data(org, store):
    cml = manager_of(org, "SUBDIV-CML", "br.items.manage")
    res = send(cml, "put", path(store, "profile"), {"gauge": "MG"})
    assert (res.status_code, error_code(res)) == (403, "scope_too_narrow")
    res = send(cml, "put", path(store, "reorder-levels"), {"pool": "IMP", "office": None, "level": "5"})
    assert (res.status_code, error_code(res)) == (403, "scope_too_narrow")


def test_office_settings_are_written_only_inside_the_offices_the_caller_reaches(org, admin, store):
    cml = manager_of(org, "SUBDIV-CML", "br.items.manage")
    ok = send(cml, "put", path(store, "office-settings"), {"office": "SSAE/WAY-CML", "sanction_scale": "40"})
    assert ok.status_code == 200 and ok.json() == {
        "office": "SSAE/WAY-CML",
        "sanction_scale": "40.000",
        "is_enabled": True,
    }
    outside = send(cml, "put", path(store, "office-settings"), {"office": "SSAE/WAY-CTG", "sanction_scale": "9"})
    assert outside.status_code == 404  # an office out of reach looks like one that does not exist


def test_office_settings_and_reorder_levels_are_listed_only_for_offices_in_reach(org, admin, store):
    for key in ("SSAE/WAY-CML", "SSAE/WAY-CTG"):
        assert (
            send(admin, "put", path(store, "office-settings"), {"office": key, "sanction_scale": "10"}).status_code
            == 200
        )
        assert (
            send(admin, "put", path(store, "reorder-levels"), {"pool": "IMP", "office": key, "level": "3"}).status_code
            == 200
        )
    assert (
        send(admin, "put", path(store, "reorder-levels"), {"pool": "IMP", "office": None, "level": "8"}).status_code
        == 200
    )
    assert len(send(admin, "get", path(store, "office-settings")).json()) == 2
    assert len(send(admin, "get", path(store, "reorder-levels")).json()) == 3
    cml = manager_of(org, "SUBDIV-CML", "br.items.manage")
    settings = send(cml, "get", path(store, "office-settings")).json()
    levels = send(cml, "get", path(store, "reorder-levels")).json()
    assert [s["office"] for s in settings] == ["SSAE/WAY-CML"]
    assert [row["office"] for row in levels] == ["SSAE/WAY-CML"]  # no CTG row, no organization default


def test_a_reorder_level_can_be_removed_and_a_pool_must_exist(org, admin, store):
    body = {"pool": "IMP", "office": "SSAE/WAY-CML", "level": "4"}
    assert send(admin, "put", path(store, "reorder-levels"), body).status_code == 200
    gone = send(admin, "put", path(store, "reorder-levels"), {**body, "level": None})
    assert gone.status_code == 200 and gone.json()["level"] is None
    assert send(admin, "get", path(store, "reorder-levels")).json() == []
    assert send(admin, "put", path(store, "reorder-levels"), {"pool": "NOPE", "level": "1"}).status_code == 404
    assert send(admin, "put", path(store, "reorder-levels"), {"pool": "IMP", "level": "-2"}).status_code == 400
