"""BR masters: pools, grades and units are configuration, not demo data. The step is idempotent and records nothing,
so `seed_br_demo --reset` leaves them in place."""

from apps.br_org import services as org_services
from apps.br_org.seeding import SeedContext, br_seed
from core.accounts.models import User
from core.common.exceptions import NotFoundError

from . import services


@br_seed(order=15, name="item_masters")
def seed_item_masters(ctx: SeedContext) -> None:
    actor = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
    if actor is None:
        raise NotFoundError()
    made = services.ensure_masters(actor, org_services.br_organization())
    ctx.result.created += sum(made.values())
