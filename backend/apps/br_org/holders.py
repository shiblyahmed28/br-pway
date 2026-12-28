"""Who holds a post, now or at a moment. The one answer for approvals, codes, messages and papers.

An acting person takes the place of the holder while the acting time runs. A store without a keeper is kept by its SSAE.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.accounts.models import User
from core.organizations.models import Organization
from core.rbac.models import RoleAssignment

from . import selectors
from .models import ActingAssignment, BrRoleProfile, Employee, Office

DHAKA = ZoneInfo("Asia/Dhaka")
KEEPER, IN_CHARGE = "SK", "SSAE"
IN_CHARGE_RIGHT = "br.store.approve"  # who holds it at a store is its In-Charge
ACTING_POSTS = ("SSAE", "AEN", "SAEN", "DEN")  # the posts somebody can act for (docs/WORKFLOW.md)


def _day(at: datetime) -> date:
    return at.astimezone(DHAKA).date()


def running(at: datetime | None = None) -> QuerySet[ActingAssignment]:
    """The acting times that run at `at` (now)."""
    moment = at or timezone.now()
    rows = (
        ActingAssignment.objects.filter(starts_on__lte=_day(moment), ends_on__gte=_day(moment))
        .filter(Q(ended_at__isnull=True) | Q(ended_at__gt=moment))
        .select_related("office", "person", "absent")
    )
    return rows if at is not None else rows.filter(person__is_active=True)


def regular(office: Office, post: str, at: datetime | None = None) -> list[User]:
    """The people the post was given to, whether they are on leave or not."""
    moment = at or timezone.now()
    rows = RoleAssignment.objects.filter(
        role__br_profile__office=office, role__br_profile__post=post, br_acting__isnull=True, user__is_active=True
    ).filter(
        Q(valid_from__isnull=True) | Q(valid_from__lte=_day(moment)),
        Q(valid_to__isnull=True) | Q(valid_to__gte=_day(moment)),
    )
    if at is None:
        rows = rows.filter(is_active=True)
    else:
        rows = rows.filter(created_at__lte=at).filter(Q(is_active=True) | Q(revoked_at__gt=at))
    return list(User.objects.filter(pk__in=rows.values("user_id")).order_by("username"))


def holders(office: Office, post: str, at: datetime | None = None) -> list[User]:
    """The people who may act for `post` in `office`, now or at the moment `at`."""
    acting = running(at).filter(office=office, post=post).first()
    if acting is not None:
        return [acting.person]
    found = regular(office, post, at)
    if not found and post == KEEPER and office.warehouse_id is not None:
        return holders(office, IN_CHARGE, at)
    return found


def holder_ids(office: Office | None, posts: Iterable[str], at: datetime | None = None) -> list[uuid.UUID]:
    if office is None:
        return []
    return sorted({user.pk for post in posts for user in holders(office, post, at)})


def has_keeper(office: Office) -> bool:
    return bool(regular(office, KEEPER))


def chain(office: Office | None) -> list[Office]:
    """The office and every office above it."""
    out: list[Office] = []
    while office is not None and len(out) < 20:
        out.append(office)
        office = office.parent
    return out


def is_in_charge(user: User, organization: Organization, office: Office) -> bool:
    """Whether the person decides as the In-Charge of this store now, so their own paper needs no In-Charge step.
    Not while somebody acts for them."""
    if not selectors.office_qs(user, organization, IN_CHARGE_RIGHT).filter(pk=office.pk).exists():
        return False
    return office.warehouse_id is None or user.pk not in absent_ids(organization, office.warehouse_id)


# ---------------------------------------------------------------- for the approval engine
def _chain_of(organization: Organization, warehouse_id: uuid.UUID) -> list[Office]:
    return chain(Office.objects.filter(organization=organization, warehouse_id=warehouse_id).first())


def absent_ids(organization: Organization, warehouse_id: uuid.UUID) -> set[uuid.UUID]:
    """People who may not answer for this store now, because somebody acts for them. A person who also holds another
    post above the store keeps that one."""
    offices = _chain_of(organization, warehouse_id)
    rows = list(running().filter(office__in=offices)) if offices else []
    if not rows:
        return set()
    away = {user.pk for row in rows for user in regular(row.office, row.post)}
    if away:
        for office_id, post in BrRoleProfile.objects.filter(office__in=offices).values_list("office_id", "post"):
            office = next(o for o in offices if o.pk == office_id)
            if post != "REQ":
                away -= {user.pk for user in holders(office, post)}
    return away


def changed_since(organization: Organization, warehouse_id: uuid.UUID, since: datetime) -> bool:
    """Whether anybody acted for a post at or above the store between `since` and now."""
    return (
        ActingAssignment.objects.filter(
            office__in=_chain_of(organization, warehouse_id),
            starts_on__lte=timezone.localdate(),
            ends_on__gte=_day(since),
        )
        .filter(Q(ended_at__isnull=True) | Q(ended_at__gte=since))
        .exists()
    )


def note(
    organization: Organization, warehouse_id: uuid.UUID, user_id: uuid.UUID, at: datetime
) -> dict[str, str] | None:
    """For whom the person answered at that moment, in both languages; None when they answered for themselves."""
    offices = _chain_of(organization, warehouse_id)
    row = running(at).filter(person_id=user_id, office__in=offices).order_by("office__level__rank").last()
    if row is None or user_id in {user.pk for office in offices for user in _own_posts(office, at)}:
        return None
    return acting_words(row)


def _own_posts(office: Office, at: datetime) -> list[User]:
    return [user for post in ACTING_POSTS for user in regular(office, post, at)]


def acting_words(row: ActingAssignment) -> dict[str, str]:
    """The post and the person somebody acted for: `{post, office_bn, office_en, name_bn, name_en}`."""
    absent = Employee.objects.filter(user=row.absent).first() if row.absent_id else None
    return {
        "post": row.post,
        "office_bn": row.office.name_bn,
        "office_en": row.office.name_en,
        "name_bn": absent.name_bn if absent else "",
        "name_en": absent.name_en if absent else "",
    }


# ---------------------------------------------------------------- the posts of one person
def posts_now(user: User, organization: Organization) -> list[BrRoleProfile]:
    """The posts the person may act for now: their own unless somebody acts for them, and those they act for."""
    mine = selectors.user_profiles(user, organization)
    return [p for p in mine if any(h.pk == user.pk for h in holders(p.office, p.post))]
