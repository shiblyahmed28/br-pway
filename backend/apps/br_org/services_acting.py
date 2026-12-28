"""Naming somebody who acts for the holder of a post while that person is away (docs/WORKFLOW.md, "Office rules")."""

from __future__ import annotations

import uuid
from datetime import date

from django.db import transaction
from django.utils import timezone

from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import ConflictError, NotFoundError, PermissionDeniedError, ValidationFailed
from core.organizations.models import Organization
from core.rbac import selectors as rbac_selectors
from core.rbac import services as rbac_services

from . import holders, selectors
from .models import ActingAssignment, BrRoleProfile, Employee, Office, OfficeStatus
from .services_hrm import system_actor

ADMIN = "br.org.manage"
NOT_OFFICERS = ("SK", "REQ")


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def may_name(actor: User, office: Office) -> bool:
    """The Admin, or an officer (or who acts for one) of the office directly above."""
    if ADMIN in _rights(actor, office.organization):
        return True
    parent = office.parent
    if parent is None:
        return False
    posts = BrRoleProfile.objects.filter(office=parent).exclude(post__in=NOT_OFFICERS).values_list("post", flat=True)
    return actor.pk in holders.holder_ids(parent, posts)


def _rights(actor: User, organization: Organization) -> set[str]:
    return {ADMIN} if rbac_selectors.has_permission(actor, organization, ADMIN) else set()


def _guard(actor: User, office: Office) -> None:
    if not may_name(actor, office):
        raise PermissionDeniedError(
            "Only the Admin or the officer one level up can name an acting person.",
            message_bn="শুধু অ্যাডমিন বা এক ধাপ উপরের কর্মকর্তা ভারপ্রাপ্ত ব্যক্তি নির্ধারণ করতে পারেন।",
        )


@transaction.atomic
def name_acting(
    actor: User, office: Office, post: str, person: User, *, starts_on: date, ends_on: date, reason: str
) -> ActingAssignment:
    """`person` acts for `post` in `office` from `starts_on` to `ends_on`, both days included. They get the role of the
    post for those days only; codes and approvals go to them, and the open approvals move over on the first day."""
    _guard(actor, office)
    if office.status == OfficeStatus.CLOSED:
        raise ConflictError("The office is closed.", message_bn="অফিসটি বন্ধ।", code="closed")
    if post not in holders.ACTING_POSTS:
        raise _invalid("post", "Nobody can act for this post.", "এই পদে ভারপ্রাপ্ত দেওয়া যায় না।")
    # the row of the post is the lock: two people cannot name somebody for it at the same moment
    profile = (
        BrRoleProfile.objects.select_for_update(of=("self",)).filter(office=office, post=post).select_related("role")
    ).first()
    if profile is None:
        raise _invalid("post", "The office does not have this post.", "এই অফিসে পদটি নেই।", "not_found")
    if starts_on > ends_on:
        raise _invalid("ends_on", "The last day is before the first day.", "শেষ দিন শুরুর দিনের আগে।")
    if starts_on < timezone.localdate():
        raise _invalid("starts_on", "The first day cannot be in the past.", "শুরুর দিন অতীতে হতে পারে না।", "past")
    reason = reason.strip()
    if not reason:
        raise _invalid("reason", "Say why.", "কারণ লিখুন।", "required")
    employee = Employee.objects.filter(organization=office.organization, user=person, is_active=True).first()
    if employee is None or not person.is_active:
        raise _invalid("person", "This person has no open login.", "এই ব্যক্তির সচল লগইন নেই।", "not_found")
    regular = holders.regular(office, post)
    if any(user.pk == person.pk for user in regular):
        raise _invalid("person", "This person holds the post already.", "এই ব্যক্তি নিজেই এই পদে আছেন।", "holds_post")
    clash = ActingAssignment.objects.filter(
        office=office, post=post, ended_at__isnull=True, starts_on__lte=ends_on, ends_on__gte=starts_on
    )
    if clash.exists():
        raise ConflictError(
            "Somebody already acts for this post in these days.",
            message_bn="এই দিনগুলোতে পদটিতে ইতিমধ্যে একজন ভারপ্রাপ্ত আছেন।",
            code="overlap",
        )
    assignment = rbac_services.assign_role(
        system_actor(), office.organization,
        {"user": person.pk, "role": profile.role_id, "valid_from": starts_on, "valid_to": ends_on, "reason": reason},
    )  # fmt: skip
    acting = ActingAssignment.objects.create(
        organization=office.organization, office=office, post=post, person=person,
        absent=regular[0] if regular else None, starts_on=starts_on, ends_on=ends_on, reason=reason,
        assignment=assignment, created_by=actor, updated_by=actor,
    )  # fmt: skip
    audit.record(
        actor, "br_org.acting.named", acting,
        {"office": [None, office.key], "post": [None, post], "person": [None, person.username],
         "starts_on": [None, starts_on.isoformat()], "ends_on": [None, ends_on.isoformat()], "reason": [None, reason]},
        organization=office.organization, org_unit_id=office.org_unit_id,
    )  # fmt: skip
    _move_approvals(office)
    return acting


@transaction.atomic
def end_acting(actor: User, organization: Organization, pk: uuid.UUID) -> ActingAssignment:
    """The absent person is back early, or the plan is off. The row stays: papers of that time show both names."""
    acting = (
        ActingAssignment.objects.select_for_update(of=("self",))
        .select_related("office__organization", "office__parent", "assignment__role", "assignment__user")
        .filter(organization=organization, pk=pk)
        .first()
    )
    if acting is None:
        raise NotFoundError()
    _guard(actor, acting.office)
    if acting.ended_at is not None or acting.ends_on < timezone.localdate():
        raise ConflictError("This acting time is over.", message_bn="এই ভারপ্রাপ্তির মেয়াদ শেষ।", code="over")
    acting.ended_at, acting.ended_by, acting.updated_by = timezone.now(), actor, actor
    acting.save()
    rbac_services.revoke_assignment(system_actor(), acting.assignment)
    audit.record(
        actor, "br_org.acting.ended", acting, {"ended_at": [None, acting.ended_at.isoformat()]},
        organization=organization, org_unit_id=acting.office.org_unit_id,
    )  # fmt: skip
    _move_approvals(acting.office)
    return acting


def _move_approvals(office: Office) -> int:
    stores = [o.warehouse_id for o in [office, *selectors.descendants(office)] if o.warehouse_id is not None]
    return engine.follow_roster(office.organization, stores)


def follow_the_day() -> int:
    """Just after midnight: acting times that begin today or ended yesterday move the open approvals."""
    from datetime import timedelta

    today = timezone.localdate()
    rows = ActingAssignment.objects.filter(ended_at__isnull=True).select_related("office__organization")
    turning = rows.filter(starts_on=today) | rows.filter(ends_on=today - timedelta(days=1))
    offices = {row.office_id: row.office for row in turning}
    return sum(_move_approvals(office) for office in offices.values())


# ---------------------------------------------------------------- what the screen reads
def acting_of(actor: User, organization: Organization) -> list[ActingAssignment]:
    """The acting times of the offices the person can see, the newest first."""
    offices = selectors.office_qs(actor, organization, "br.org.view")
    return list(
        ActingAssignment.objects.filter(organization=organization, office__in=offices)
        .select_related("office__organization", "office__parent", "person", "absent")
        .order_by("-starts_on", "office__key", "post")[:500]
    )


def posts_to_name(actor: User, organization: Organization) -> list[BrRoleProfile]:
    """The posts the person may name somebody for."""
    offices = selectors.office_qs(actor, organization, "br.org.view").exclude(status=OfficeStatus.CLOSED)
    rows = BrRoleProfile.objects.filter(office__in=offices, post__in=holders.ACTING_POSTS)
    allowed: dict[uuid.UUID, bool] = {}
    out = []
    for profile in rows.select_related("office__organization", "office__parent", "role").order_by(
        "office__level__rank", "office__sort", "office__key", "post"
    ):
        if profile.office_id not in allowed:
            allowed[profile.office_id] = may_name(actor, profile.office)
        if allowed[profile.office_id]:
            out.append(profile)
    return out


def candidates(actor: User, organization: Organization) -> list[Employee]:
    """Who the person may name: everybody with an open login in the offices they can see."""
    offices = selectors.office_qs(actor, organization, "br.org.view")
    rows = Employee.objects.filter(organization=organization, office__in=offices, is_active=True, user__is_active=True)
    return list(rows.exclude(user=actor).select_related("designation", "office").order_by("name_en"))
