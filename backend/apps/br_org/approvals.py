"""BR approver resolvers for core's approval engine (D-BR-012). A chain is a list of these codes (settings such as
`br.chain.opening`); each names the holders of the posts of one office above or at the store. The engine still keeps
only those who hold the document's approve permission for the store, so naming someone gives no right by itself."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from apps.workflow import registry
from core.rbac import selectors as rbac
from core.settings_registry import selectors as settings_selectors

from .models import BrRoleProfile, Office

INCHARGE_POSTS = ("SSAE",)
DIVISION_POSTS = ("DEN",)
ZONE_POSTS = ("CE", "ACE")
SUBDIV_POSTS = {"aen": ("AEN",), "saen": ("SAEN",), "either": ("AEN", "SAEN")}


SUBDIV_RULE = "br.approver.subdiv"


def store_office(ctx: registry.ResolveContext) -> Office | None:
    return Office.objects.filter(organization=ctx.organization, warehouse_id=ctx.warehouse_id).first()


def ancestor(office: Office | None, level_code: str) -> Office | None:
    """The nearest office at or above `office` at this level."""
    seen: set[uuid.UUID] = set()
    while office is not None and office.pk not in seen:
        if office.level.code == level_code:
            return office
        seen.add(office.pk)
        office = office.parent
    return None


def holders(ctx: registry.ResolveContext, office: Office | None, posts: Iterable[str]) -> list[uuid.UUID]:
    if office is None:
        return []
    role_ids = BrRoleProfile.objects.filter(office=office, post__in=list(posts)).values_list("role_id", flat=True)
    users: set[uuid.UUID] = set()
    for role_id in role_ids:
        users.update(rbac.user_ids_with_role(ctx.organization, role_id))
    return sorted(users)


def office_in_charge(ctx: registry.ResolveContext) -> list[uuid.UUID]:
    return holders(ctx, store_office(ctx), INCHARGE_POSTS)


def sub_division(ctx: registry.ResolveContext) -> list[uuid.UUID]:
    mode = str(
        ctx.rules.get(SUBDIV_RULE)
        or settings_selectors.get(SUBDIV_RULE, org=ctx.organization, warehouse=ctx.warehouse_id)
    )
    return holders(ctx, ancestor(store_office(ctx), "SUBDIV"), SUBDIV_POSTS.get(mode, SUBDIV_POSTS["either"]))


def division(ctx: registry.ResolveContext) -> list[uuid.UUID]:
    return holders(ctx, ancestor(store_office(ctx), "DIV"), DIVISION_POSTS)


def zone(ctx: registry.ResolveContext) -> list[uuid.UUID]:
    return holders(ctx, ancestor(store_office(ctx), "ZONE"), ZONE_POSTS)


RESOLVERS = (
    registry.Resolver("office_in_charge", "Store In-Charge", "স্টোর ইনচার্জ", office_in_charge),
    registry.Resolver("sub_division", "Sub-division (AEN/SAEN)", "উপ-বিভাগ (এইএন/এসএইএন)", sub_division),
    registry.Resolver("division", "Division (DEN)", "বিভাগ (ডিইএন)", division),
    registry.Resolver("zone", "Zone (CE)", "জোন (সিই)", zone),
)


def register() -> None:
    registry.keep_rules(SUBDIV_RULE)
    for resolver in RESOLVERS:
        registry.register_resolver(resolver)
