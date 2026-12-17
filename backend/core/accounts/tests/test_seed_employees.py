from io import StringIO

import pytest
from django.core.management import call_command

from core.accounts.models import Employee, User
from core.organizations.models import Organization

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("SEED_DEMO_PASSWORD", "Test-only-9x!")


def seed():
    out = StringIO()
    call_command("seed_demo", stdout=out)
    return out.getvalue()


def test_demo_employees_and_twenty_receivers():
    seed()
    spectrum = Organization.objects.get(code="SPECTRUM-DEMO")
    assert Employee.objects.for_org(spectrum).count() == 10 + 20  # 10 demo users (not superadmin, not demo2admin) + 20
    assert Employee.objects.for_org(Organization.objects.get(code="DEMO-2")).count() == 1
    receivers = Employee.objects.for_org(spectrum).filter(email="")
    assert receivers.count() == 20 and all(e.user_id is None and e.name_bn for e in receivers)
    assert Employee.objects.get(email="abul@demo.invalid").org_unit_id is not None


def test_second_run_adds_nothing_and_links_users_that_signed_in_since(user_factory):
    seed()
    before = Employee.objects.count()
    user = user_factory(username="abul")  # first sign-in happened after the first seed
    seed()
    assert Employee.objects.count() == before
    assert Employee.objects.get(email="abul@demo.invalid").user_id == user.pk
    assert User.objects.filter(username="abul").count() == 1
