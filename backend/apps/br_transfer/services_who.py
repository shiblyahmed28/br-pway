"""br_transfer: who orders a transfer (docs/WORKFLOW.md, "Store-to-store transfer"). The one place that decides it.

Both stores under one AEN/SAEN: that officer. Under different AEN/SAEN of one DEN: the DEN. Under different DEN: the CE.
From one zone to the other: the CE of the zone that sends."""

from __future__ import annotations

from dataclasses import dataclass

from apps.br_org import holders
from apps.br_org.approvals import DIVISION_POSTS, SUBDIV_POSTS, SUBDIV_RULE, ZONE_POSTS, ancestor
from apps.br_org.models import Employee, Office, OfficeRoleTemplate
from apps.br_org.rules import setting
from core.accounts.models import User


@dataclass(frozen=True)
class Orderer:
    office: Office
    posts: tuple[str, ...]


def posts_of(office: Office) -> tuple[str, ...]:
    """The posts of this office that may order a transfer."""
    if office.level.code == "SUBDIV":
        return SUBDIV_POSTS.get(str(setting(SUBDIV_RULE, office)), SUBDIV_POSTS["either"])
    return {"DIV": DIVISION_POSTS, "ZONE": ZONE_POSTS}.get(office.level.code, ())


def who_orders(source: Office, destination: Office) -> Orderer | None:
    """The office whose officer orders a transfer between these two stores. None when no such office is above them."""
    for level in ("SUBDIV", "DIV", "ZONE"):
        above = ancestor(source, level)
        if above is not None and above == ancestor(destination, level):
            return Orderer(above, posts_of(above))
    zone = ancestor(source, "ZONE")  # between the zones: the sending one
    return Orderer(zone, posts_of(zone)) if zone is not None else None


def post_held(user: User, orderer: Orderer | None) -> str:
    """The post by which this person is that officer now, or empty."""
    if orderer is None:
        return ""
    return next((p for p in orderer.posts if any(h.pk == user.pk for h in holders.holders(orderer.office, p))), "")


def printed_name(user: User, office: Office, post: str) -> str:
    """How an officer is named on a challan: name, post and office."""
    person = Employee.objects.filter(user=user).first()
    title = OfficeRoleTemplate.objects.filter(level=office.level, post=post).values_list("name_bn", flat=True).first()
    return f"{person.name_bn if person else user.display_name or user.username}, {title or post}, {office.name_bn}"
