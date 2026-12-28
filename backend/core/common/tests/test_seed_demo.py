import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from core.accounts.models import User
from core.accounts.seed import DEMO_USERS
from core.common import seeding
from core.common.seeding import SeedContext, SeedResult

pytestmark = pytest.mark.django_db  # the organizations seeder writes to the database


def ids() -> set:
    return set(User.objects.values_list("pk", "external_id"))


def run(*args: str, **kw) -> str:
    from io import StringIO

    out = StringIO()
    call_command("seed_demo", *args, stdout=out, **kw)
    return out.getvalue()


def test_seeds_every_demo_user_from_manuals():
    run()
    assert set(User.objects.values_list("username", flat=True)) == {u for u, _ in DEMO_USERS}
    assert len(DEMO_USERS) == 12
    assert User.objects.get(username="orgadmin").email == "orgadmin@demo.invalid"
    assert User.objects.get(is_super_admin=True).username == "superadmin"


def test_seeding_twice_creates_no_duplicates():
    first = run()
    second = run()
    assert "created 12, already there 0" in first
    assert "created 0, already there 12" in second
    assert User.objects.count() == 12


def test_reset_is_refused_unless_debug(settings):
    run()
    settings.DEBUG = False
    with pytest.raises(CommandError, match="DEBUG"):
        run("--reset")
    assert User.objects.count() == 12  # nothing was touched


def test_reset_keeps_identities_so_signed_in_users_still_match(settings):
    run()
    before = ids()
    settings.DEBUG = True
    out = run("--reset")
    assert "reset accounts" not in out and "created 0, already there 12" in out
    assert ids() == before  # same users, nothing deleted or re-created


def test_profile_option_and_unknown_seeder():
    assert "[test]" in run("--profile", "test")
    assert "[large]" in run("--profile", "large")
    with pytest.raises(CommandError):
        run("--profile", "nonsense")
    with pytest.raises(CommandError, match="No seeder named"):
        run("--only", "does-not-exist")


def test_seeders_run_in_order_and_reset_in_reverse(settings, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(seeding, "_registry", {})
    monkeypatch.setattr(seeding, "discover", lambda: None)

    def register(name: str, order: int) -> None:
        def run_it(ctx: SeedContext) -> SeedResult:
            calls.append(f"run {name}")
            return SeedResult()

        def reset_it(ctx: SeedContext) -> int:
            calls.append(f"reset {name}")
            return 0

        seeding.seeder(name, order=order, reset=reset_it)(run_it)

    for name, order in (("stock", 50), ("masters", 20), ("identity", 10)):
        register(name, order)
    settings.DEBUG = True
    run("--reset")
    assert calls == [
        "reset stock",
        "reset masters",
        "reset identity",
        "run identity",
        "run masters",
        "run stock",
    ]
    assert SeedContext(profile="demo").profile == "demo"
