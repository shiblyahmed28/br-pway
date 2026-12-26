"""Seed steps of br_comms."""

from apps.br_org import services as org_services
from apps.br_org.seeding import SeedContext, br_seed
from core.notifications.models import NotificationRule

# Core's own rule for a role given to a person. BR sends its own `br.role.assigned` notice (matrix, Bangla and English
# wording, to the person and the Admin), so with both on a new user got two notices for one role.
CORE_RULES_REPLACED_BY_BR = ("rbac.assignment.created",)


@br_seed(order=56, name="one_role_notice")
def seed_one_role_notice(ctx: SeedContext) -> None:
    """Switch off core's "Role granted" rule: BR's `br.role.assigned` is the one notice (rule data, not core code)."""
    organization = org_services.br_organization()
    for event_type in CORE_RULES_REPLACED_BY_BR:
        rules = NotificationRule.objects.filter(organization=organization, event_type=event_type, is_active=True)
        if rules.update(is_active=False):
            ctx.result.created += 1
        else:
            ctx.result.existing += 1
