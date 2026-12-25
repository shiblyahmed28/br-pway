"""0.4: the BR demo seed framework. Idempotent, `--only`, and `--reset` removes demo rows only."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.br_org import seeding, services
from apps.br_org.models import SeedRecord
from core.accounts.models import User
from core.organizations.models import Organization
from core.settings_registry.models import TerminologyOverride

pytestmark = pytest.mark.django_db

DEMO_KEYS = ["demo:one", "demo:two"]
OTHER_KEYS = ["demo:three"]


@pytest.fixture
def steps(settings):
    """Two throw-away steps (a core table stands in for BR data) and a clean registry afterwards."""
    settings.BR_DEMO_MODE = True
    seeding.steps()  # import every app's seeds first, so they are registered before we set them aside
    before = dict(seeding._steps)
    seeding._steps.clear()  # these tests count rows: only the throw-away steps below run

    @seeding.br_seed(order=10, name="test-first")
    def first(ctx):
        org = Organization.objects.get(code="BR")
        for key in DEMO_KEYS:
            ctx.get_or_create(TerminologyOverride, organization=org, key=key, defaults={"text_en": "x"})

    @seeding.br_seed(order=20, name="test-second")
    def second(ctx):
        org = Organization.objects.get(code="BR")
        for key in OTHER_KEYS:
            ctx.get_or_create(TerminologyOverride, organization=org, key=key, defaults={"text_en": "y"})

    yield
    seeding._steps.clear()
    seeding._steps.update(before)


def seed_command(*args: str) -> str:
    out = StringIO()
    call_command("seed_br_demo", *args, stdout=out)
    return out.getvalue()


def keys() -> set[str]:
    return set(TerminologyOverride.objects.filter(key__startswith="demo:").values_list("key", flat=True))


def test_steps_run_in_order(steps):
    names = [s.name for s in seeding.steps() if s.name.startswith("test-")]
    assert names == ["test-first", "test-second"]


def test_seeding_twice_creates_no_duplicates(steps):
    first = seed_command()
    assert "seed test-first: created 2, already there 0" in first
    second = seed_command()
    assert "seed test-first: created 0, already there 2" in second
    assert "seed test-second: created 0, already there 1" in second
    assert TerminologyOverride.objects.filter(key__startswith="demo:").count() == 3
    assert SeedRecord.objects.count() == 3


def test_the_command_runs_br_setup_first(steps):
    out = seed_command()
    assert "CREATED   organization: BR" in out
    assert Organization.objects.filter(code="BR").exists()


def test_only_runs_one_step(steps):
    seed_command("--only", "test-second")
    assert keys() == set(OTHER_KEYS)


def test_unknown_step_is_an_error(steps):
    with pytest.raises(CommandError, match="No seed step named 'nope'"):
        seed_command("--only", "nope")


def test_reset_removes_demo_rows_only(steps):
    seed_command()
    org = Organization.objects.get(code="BR")
    mine = TerminologyOverride.objects.create(organization=org, key="mine:keep", text_en="keep")
    stranger = Organization.objects.create(code="OTHER", name_en="Other")
    theirs = TerminologyOverride.objects.create(organization=stranger, key="demo:one", text_en="theirs")
    out = seed_command("--reset")
    assert "reset done: 3 rows" in out
    assert keys() == {"demo:one"}  # only the other organization's, user-made row with a demo-looking key
    assert TerminologyOverride.objects.filter(pk=theirs.pk).exists()
    assert TerminologyOverride.objects.filter(pk=mine.pk).exists()
    assert Organization.objects.filter(code="BR").exists()  # br_setup data is not demo data
    assert SeedRecord.objects.count() == 0


def test_reset_one_step(steps):
    seed_command()
    seed_command("--reset", "--only", "test-second")
    assert keys() == set(DEMO_KEYS)


def test_reset_then_seed_again_restores_the_demo(steps):
    seed_command()
    seed_command("--reset")
    seed_command()
    assert keys() == set(DEMO_KEYS + OTHER_KEYS)


def test_reset_refuses_when_demo_mode_is_off(steps, settings):
    seed_command()
    settings.BR_DEMO_MODE = False
    with pytest.raises(CommandError, match="BR_DEMO_MODE is false"):
        seed_command("--reset")
    assert keys() == set(DEMO_KEYS + OTHER_KEYS)  # nothing was deleted


def test_a_row_another_row_depends_on_is_kept_not_crashed(steps):
    """Reset must not fail on a protected row: it keeps it and says so."""
    seed_command()
    org = Organization.objects.get(code="BR")
    ctx = seeding.SeedContext("test-first")
    ctx.record(org)  # pretend the seed also created the organization, which the terms still point at
    seeding.reset("test-first")
    assert Organization.objects.filter(code="BR").exists()


def test_two_steps_with_the_same_name_are_refused(steps):
    with pytest.raises(ValueError, match="already registered"):

        @seeding.br_seed(order=99, name="test-first")
        def clash(ctx):  # pragma: no cover
            pass


def test_describe_and_apply_defaults_still_work_without_steps():
    assert services.apply_br_defaults().conflicts == []


def test_an_empty_installation_gets_the_administrator_the_seed_acts_as(settings):
    """`make seed-br` on a new database stopped with "Not found": only core's own demo seed made a super admin."""
    settings.ADAPTERS = {**settings.ADAPTERS, "keycloak_admin": "mock"}
    User.objects.filter(is_super_admin=True).update(is_active=False)
    seed_command("--only", "system_admin")
    made = User.objects.get(is_super_admin=True, is_active=True)
    assert made.username == "br.system"
    seed_command("--only", "system_admin")  # and not a second one
    assert User.objects.filter(is_super_admin=True, is_active=True).count() == 1
    first = min(seeding.steps(), key=lambda s: s.order)
    assert first.name == "system_admin"


def test_a_real_install_gets_the_offices_and_roles_but_no_demo_person_or_item(db):
    """Audit 10.3 (D-BR-106): `br_setup` alone left an installation without office levels, offices and roles."""
    from apps.br_org.models import Employee, Office, OfficeLevel
    from apps.masterdata.models import Item
    from core.rbac.models import Role

    with pytest.raises(CommandError, match="create_super_admin"):
        call_command("br_setup", "--structure", stdout=StringIO())
    User.objects.create(username="boss", keycloak_sub="kc-boss", is_super_admin=True, is_active=True)
    for _ in range(2):  # the second time changes nothing
        call_command("br_setup", "--structure", stdout=StringIO())
        assert Office.objects.count() == 83 and OfficeLevel.objects.count() == 5
        assert Office.objects.get(key="SSAE/WAY-CML").role_profiles.exists()
    assert Role.objects.filter(code="BR-ADMIN").count() == 1  # for a second administrator
    assert not Employee.objects.exists() and not Item.objects.exists()
