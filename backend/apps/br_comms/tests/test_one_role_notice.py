"""A new user gets one "role assigned" notice, not two (BR's own; core's "Role granted" rule is switched off)."""

import pytest

from apps.br_org import seeding
from core.notifications.models import NotificationRule

pytestmark = pytest.mark.django_db


def test_the_core_role_granted_rule_is_switched_off_by_the_seed(org):
    rule = NotificationRule.objects.filter(organization=org, event_type="rbac.assignment.created").first()
    if rule is None:  # the test database may not carry core's default rules
        rule = NotificationRule.objects.create(
            organization=org, event_type="rbac.assignment.created", name="Role granted",
            channels=["EMAIL", "IN_APP"], recipients={"event_user": True},
        )  # fmt: skip
    NotificationRule.objects.filter(pk=rule.pk).update(is_active=True)
    seeding.run(only="one_role_notice")
    rule.refresh_from_db()
    assert rule.is_active is False
    other = NotificationRule.objects.exclude(pk=rule.pk).filter(is_active=True, organization=org)
    assert all(r.event_type != "rbac.assignment.created" for r in other)  # nothing else was switched
    seeding.run(only="one_role_notice")  # safe to run again
    rule.refresh_from_db()
    assert rule.is_active is False
