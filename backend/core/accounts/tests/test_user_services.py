"""User administration (core.accounts.services)."""

import pytest
from django.db import IntegrityError
from django.utils import timezone

from core.accounts import services
from core.accounts.models import User, UserProfile
from core.audit.models import ApiSession
from core.common.exceptions import ConflictError, PermissionDeniedError, ValidationFailed
from core.organizations.models import OrganizationMembership
from core.organizations.tests.factories import make_org

pytestmark = pytest.mark.django_db
NEW = {"username": "rahim", "email": "Rahim@Example.test", "display_name": "Abdur Rahim", "designation": "Engineer"}


@pytest.fixture
def admin(user_factory):
    return user_factory(username="boss", is_super_admin=True)


@pytest.fixture
def org():
    return make_org("ORG-A")


# ---- create --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"username": "A b"}, "username"),
        ({"username": "ab"}, "username"),
        ({"email": ""}, "email"),
        ({"email": "not-an-email"}, "email"),
        ({"display_name": " "}, "display_name"),
        ({"org_unit": "00000000-0000-0000-0000-000000000000"}, "org_unit"),
        ({"employee": "00000000-0000-0000-0000-000000000000"}, "employee"),
    ],
)
def test_invalid_input_is_refused(admin, org, change, field):
    with pytest.raises(ValidationFailed) as error:
        services.create_user(admin, org, {**NEW, **change})
    assert error.value.details[0]["field"] == field
    assert not User.objects.exclude(pk=admin.pk).exists()


def test_duplicate_local_username_is_refused(admin, org, user_factory):
    user_factory(username="rahim")
    with pytest.raises(ValidationFailed) as error:
        services.create_user(admin, org, dict(NEW))
    assert error.value.details[0]["code"] == "duplicate"


def test_creating_with_an_employee_links_it(admin, org):
    employee = services.create_employee(admin, org, {"employee_no": "e-1", "name_en": "Abdur Rahim"})
    user = services.create_user(admin, org, {**NEW, "employee": employee.pk})
    employee.refresh_from_db()
    assert employee.user_id == user.pk


def test_create_user_with_membership_profile_and_preferences(admin, org):
    user = services.create_user(admin, org, dict(NEW))
    assert (user.username, user.email, user.display_name) == ("rahim", "rahim@example.test", "Abdur Rahim")
    assert user.external_id and user.profile.designation == "Engineer" and user.preferences.language == "en"
    membership = OrganizationMembership.objects.get(user=user, organization=org)
    assert membership.is_active and membership.is_default


def test_a_failure_halfway_leaves_no_user(admin, org, monkeypatch):
    def boom(*args, **kwargs):
        raise IntegrityError("simulated")

    monkeypatch.setattr(UserProfile.objects, "create", boom)
    with pytest.raises(IntegrityError):
        services.create_user(admin, org, dict(NEW))
    assert not User.objects.filter(username="rahim").exists()


# ---- update ---------------------------------------------------------------------------------------------------
def test_only_a_super_admin_changes_a_super_admin(org, user_factory):
    target = user_factory(is_super_admin=True)
    with pytest.raises(PermissionDeniedError):
        services.update_user(user_factory(), org, target, {"phone": "1"})


def test_update_user(admin, org):
    user = services.create_user(admin, org, dict(NEW))
    services.update_user(admin, org, user, {"display_name": "Abdur Khan", "phone": "017", "email": "new@example.test"})
    user.refresh_from_db()
    assert (user.display_name, user.email, user.profile.phone) == ("Abdur Khan", "new@example.test", "017")


# ---- deactivate / reactivate ---------------------------------------------------------------------------
def test_cannot_deactivate_yourself_or_a_super_admin_as_a_normal_user(admin, user_factory):
    with pytest.raises(ConflictError) as error:
        services.deactivate_user(admin, admin)
    assert error.value.code == "cannot_deactivate_self"
    with pytest.raises(PermissionDeniedError):
        services.deactivate_user(user_factory(), admin)


def test_deactivating_ends_the_sessions_for_good_and_keeps_the_person(admin, org):
    """A session of before must not come back to life when the person is switched on again."""
    user = services.create_user(admin, org, dict(NEW))
    ApiSession.objects.create(session_key="s-1", user=user, started_at=timezone.now(), last_seen_at=timezone.now())
    services.deactivate_user(admin, user)
    user.refresh_from_db()
    row = ApiSession.objects.get()
    assert user.is_active is False and row.ended_at is not None
    services.reactivate_user(admin, user)
    user.refresh_from_db()
    row.refresh_from_db()
    assert user.is_active is True and row.ended_at is not None
