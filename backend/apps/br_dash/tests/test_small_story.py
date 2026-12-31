"""`seed_br_demo --profile e2e`, the demo of the browser tests, from an empty database as `make e2e` does it.

A module of its own: the other tests share an organogram that already holds the people of the big demo."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.br_dash.tests.test_demo_story import PLATE, on_hand
from apps.br_org import demo_cast
from apps.br_org.models import Employee, Office, OfficeStatus
from apps.br_org.tests.found import found
from apps.br_transfer.models import TransferOrderInfo, TransferStage
from apps.inventory.models import InventoryBalance
from apps.masterdata.models import Item
from core.accounts.models import User

pytestmark = pytest.mark.django_db


def test_the_small_story_of_the_browser_tests(settings, monkeypatch):
    """Rajbari and Kushtia with everything the scenes need, Kashiani, a neighbour, 30 items."""
    from apps.br_items.seeds import WANTED, small_list

    who = demo_cast.E2E
    rows = [{"name_bn": name, "group_code": "FAST", "pool_codes": ["PET"]} for name in (*WANTED, *map(str, range(90)))]
    short = small_list(rows, who.items)
    assert len(short) == 30 and {r["name_bn"] for r in short} >= set(WANTED)

    settings.BR_DEMO_MODE = settings.BR_SEED_ITEMS = settings.BR_SEED_HISTORY = True
    monkeypatch.setattr(demo_cast, "_active", demo_cast.DEMO)
    User.objects.create(external_id="sub-seed-super", username="seed-super", is_super_admin=True)
    call_command("br_setup", stdout=StringIO())
    call_command("seed_br_demo", "--profile", "e2e", stdout=StringIO())
    assert demo_cast.cast() is demo_cast.DEMO  # the choice ends with the command

    assert Item.objects.count() == 30
    assert set(who.players) <= set(User.objects.values_list("username", flat=True))
    assert Employee.objects.filter(office__key="SSAE/WAY-KSNI").exists()
    stocked = set(InventoryBalance.objects.values_list("warehouse__code", flat=True))
    assert stocked == {"SSAEWAY-RB", "SSAEWAY-KST", "SSAEWAY-JS"}
    assert found(Office.objects.filter(key="SSAE/WAY-KSNI").first()).status == OfficeStatus.PROPOSED  # opens empty
    call_command("br_return_check", stdout=StringIO())  # raises when a monthly return does not add up
    assert on_hand(who.main_key, PLATE) == 12 and on_hand(who.helper_key, PLATE) == 184
    assert set(TransferOrderInfo.objects.values_list("stage", flat=True)) == {
        TransferStage.RECEIVED,
        TransferStage.IN_TRANSIT,
    }
    main, outsider = (Office.objects.get(key=k) for k in (who.main_key, who.outsider_key))
    assert main.parent_id != outsider.parent_id
    assert found(main.parent).parent_id == found(outsider.parent).parent_id
