"""br_org: read-only queries. Office scope comes from br_org.selectors once it exists (1.3)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass, field
from typing import Any, TypedDict, cast

from django.conf import settings
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.inventory.models import StockDocument, StockTransfer
from apps.inventory.models.document import DocumentState
from apps.inventory.models.transfer import TransferState
from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.organizations.models import Organization
from core.rbac import selectors as rbac_selectors
from core.rbac.scope import EVERYTHING, Scope

from .models import (
    ActingAssignment,
    BrRoleProfile,
    DashboardType,
    Employee,
    Gang,
    Office,
    OfficeRoleTemplate,
    OfficeStatus,
    Section,
)


class BrConfig(TypedDict):
    demo_mode: bool
    default_lang: str
    logo_url: str
    debug: bool


def get_public_config() -> BrConfig:
    """Non-sensitive UI configuration the shell needs before and after sign-in. Nothing office-bound lives here."""
    lang: Any = getattr(settings, "BR_DEFAULT_LANG", "bn")
    return {
        "demo_mode": bool(getattr(settings, "BR_DEMO_MODE", False)),
        "default_lang": lang if lang in ("bn", "en") else "bn",
        "logo_url": str(getattr(settings, "BR_LOGO_URL", "/br/br-logo.png")),
        "debug": bool(settings.DEBUG),  # the page of the shared parts, /dev/ui; production refuses to start with it
    }


# ---------------------------------------------------------------- offices (1.1)
@dataclass
class OfficeNode:
    office: Office
    children: list[OfficeNode] = field(default_factory=list)


def office_tree(organization_id: Any, allowed: Collection[Any] | None = None) -> list[OfficeNode]:
    """The office tree of an organization from one query: a list of root nodes, children in `sort, key` order.
    `allowed` (office ids) limits it to those offices: one whose parent is not allowed becomes a root."""
    queryset = Office.objects.filter(organization_id=organization_id).select_related("level")
    if allowed is not None:
        queryset = queryset.filter(pk__in=allowed)
    offices = list(queryset.order_by("sort", "key"))
    nodes = {o.pk: OfficeNode(o) for o in offices}
    roots: list[OfficeNode] = []
    for office in offices:
        node = nodes[office.pk]
        if office.parent_id is None or office.parent_id not in nodes:
            roots.append(node)
        else:
            nodes[office.parent_id].children.append(node)
    return roots


def descendants(office: Office) -> list[Office]:
    """Every office under `office`, at any depth (not the office itself). One query, then walked in memory."""
    children_of: dict[Any, list[Office]] = defaultdict(list)
    for row in Office.objects.filter(organization_id=office.organization_id).select_related("level"):
        children_of[row.parent_id].append(row)
    out: list[Office] = []
    stack = list(children_of.get(office.pk, []))
    while stack:
        row = stack.pop()
        out.append(row)
        stack.extend(children_of.get(row.pk, []))
    return out


def is_descendant(candidate: Office, ancestor: Office) -> bool:
    """True if `candidate` sits somewhere under `ancestor`."""
    cursor = candidate
    seen = 0
    while cursor.parent_id is not None and seen < 100:
        if cursor.parent_id == ancestor.pk:
            return True
        cursor = cursor.parent  # type: ignore[assignment]
        seen += 1
    return False


def office_by_key(organization_id: Any, key: str) -> Office | None:
    return Office.objects.filter(organization_id=organization_id, key=key).select_related("level", "parent").first()


_OPEN_TRANSFER = (
    TransferState.DRAFT,
    TransferState.APPROVED,
    TransferState.DISPATCHED,
    TransferState.PARTIALLY_RECEIVED,
)


def has_open_documents(office: Office) -> bool:
    """A draft stock document, or a transfer that is not finished, at the office's store."""
    if office.warehouse_id is None:
        return False
    if StockDocument.objects.filter(
        organization_id=office.organization_id, warehouse_id=office.warehouse_id, state=DocumentState.DRAFT
    ).exists():
        return True
    return StockTransfer.objects.filter(
        Q(source_warehouse_id=office.warehouse_id) | Q(destination_warehouse_id=office.warehouse_id),
        organization_id=office.organization_id,
        state__in=_OPEN_TRANSFER,
    ).exists()


def children_map(organization_id: Any) -> dict[Any, list[Office]]:
    """Offices that are not closed, grouped by parent id (one query). The base of every subtree walk."""
    out: dict[Any, list[Office]] = defaultdict(list)
    for row in (
        Office.objects.filter(organization_id=organization_id)
        .exclude(status=OfficeStatus.CLOSED)
        .order_by("sort", "key")
    ):
        out[row.parent_id].append(row)
    return out


def subtree(office: Office, children: dict[Any, list[Office]]) -> list[Office]:
    """`office` and every office under it, from a `children_map`."""
    found = [office]
    stack = list(children.get(office.pk, []))
    while stack:
        row = stack.pop()
        found.append(row)
        stack.extend(children.get(row.pk, []))
    return found


# ---------------------------------------------------------------- office scope (1.3). The one place BR reads scope.
def user_scope(user: User, organization: Organization, permission: str | None = None) -> Scope:
    """What the person reaches in this organization. With `permission`: exactly what core's `effective_scope` gives for
    that code (an endpoint passes the code it enforces). Without: the union over all their current roles. A super
    admin reaches everything. Nothing is computed here or in the browser (D-BR-017)."""
    if user.is_active and user.is_super_admin:
        return EVERYTHING
    if permission is not None:
        return rbac_selectors.effective_scope(user, organization, permission)
    scope = Scope()
    for _role, role_scope in rbac_selectors.role_scopes(user, organization):
        scope = scope.union(role_scope)
    return scope


def offices_in_scope(organization: Organization, scope: Scope) -> QuerySet[Office]:
    """The offices a core `Scope` reaches: org units it lists, and stores whose warehouse it lists."""
    queryset = Office.objects.filter(organization=organization).select_related("level", "parent")
    if not scope.granted:
        return queryset.none()
    if scope.everything:
        return queryset
    return queryset.filter(Q(org_unit_id__in=scope.org_unit_ids) | Q(warehouse_id__in=scope.warehouse_ids))


def office_qs(user: User, organization: Organization, permission: str | None = None) -> QuerySet[Office]:
    """Every office (any level) in the person's reach: org units their scope lists, and stores whose warehouse it
    lists. The base queryset of every office-bound endpoint."""
    return offices_in_scope(organization, user_scope(user, organization, permission))


def user_offices(user: User, organization: Organization, permission: str | None = None) -> QuerySet[Office]:
    """The SSAE/WAY (store level) offices the person can see, in key order."""
    return (
        office_qs(user, organization, permission)
        .filter(level__is_store=True)
        .exclude(status=OfficeStatus.CLOSED)
        .order_by("key")
    )


def assert_office_access(
    user: User, office: Office | None, organization: Organization, permission: str | None = None
) -> Office:
    """Return `office` when it is in the person's reach in this organization, else raise 404 (never 403: a hidden office
    must look like one that does not exist). Every endpoint that takes an office key or id goes through this."""
    if office is None or office.organization_id != organization.pk:
        raise NotFoundError()
    if not office_qs(user, organization, permission).filter(pk=office.pk).exists():
        raise NotFoundError()
    return office


def visible_office_or_404(user: User, organization: Organization, key: str, permission: str | None = None) -> Office:
    """Look an office up by key inside the person's reach: unknown and hidden keys are the same 404."""
    office = office_qs(user, organization, permission).filter(key=key).first()
    if office is None:
        raise NotFoundError()
    return office


# Highest first: the dashboard a person lands on when they hold several roles.
DASHBOARD_PRIORITY = (
    DashboardType.ADMIN,
    DashboardType.HQ,
    DashboardType.DEN,
    DashboardType.SUBDIV,
    DashboardType.INCHARGE,
    DashboardType.KEEPER,
    DashboardType.MOBILE,
)


def user_profiles(user: User, organization: Organization) -> list[BrRoleProfile]:
    """BR role profiles of the person's current role assignments, in role-code order: their own posts first, then
    those they act for."""
    role_ids = [role.pk for role, _scope in rbac_selectors.role_scopes(user, organization)]
    profiles = (
        BrRoleProfile.objects.filter(role_id__in=role_ids, office__organization=organization)
        .select_related("office", "role", "office__level")
        .order_by("role__code")
    )
    acting = set(
        ActingAssignment.objects.filter(person=user, ended_at__isnull=True, ends_on__gte=timezone.localdate())
        .values_list("assignment__role_id", flat=True)
    )  # fmt: skip
    return sorted(profiles, key=lambda p: p.role_id in acting)


def user_title(user: User, organization: Organization) -> dict[str, str]:
    """The name of the person's first role, office role or not: the administrator holds no office role."""
    roles = sorted((role for role, _scope in rbac_selectors.role_scopes(user, organization)), key=lambda r: r.code)
    return {"name_bn": roles[0].name_bn, "name_en": roles[0].name_en} if roles else {"name_bn": "", "name_en": ""}


def user_dashboard_types(user: User, organization: Organization) -> list[str]:
    """Every dashboard the person may open, the highest first (for the switcher)."""
    types = {p.dashboard_type for p in user_profiles(user, organization)}
    if rbac_selectors.has_permission(user, organization, "br.org.manage"):
        types.add(DashboardType.ADMIN)
    return [str(t) for t in DASHBOARD_PRIORITY if t in types]


def user_dashboard_type(user: User, organization: Organization) -> str | None:
    """The dashboard of the person's highest role. Admin when they can manage offices; None when they hold no BR role
    (the shell then shows the plain home)."""
    types = {p.dashboard_type for p in user_profiles(user, organization)}
    if rbac_selectors.has_permission(user, organization, "br.org.manage"):
        types.add(DashboardType.ADMIN)
    for candidate in DASHBOARD_PRIORITY:
        if candidate in types:
            return str(candidate)
    return None


def template_posts() -> list[dict[str, str]]:
    """The posts the active role templates define, one row per post (any level): for pickers (D-BR-062)."""
    seen: dict[str, dict[str, str]] = {}
    for t in OfficeRoleTemplate.objects.filter(is_active=True).order_by("level__rank", "sort", "post"):
        seen.setdefault(t.post, {"post": t.post, "name_en": t.name_en, "name_bn": t.name_bn})
    return list(seen.values())


def role_reach_count(profile: BrRoleProfile) -> int:
    """How many store warehouses the role reaches today (what core computes from its default scope)."""
    role = profile.role
    scope = rbac_selectors.scope_of_assignment(role.organization_id, "INHERIT", None, role)
    return len(scope.warehouse_ids)


def role_counts(organization_id: Any) -> dict[Any, int]:
    """How many roles each office has (the organogram shows the count)."""
    from django.db.models import Count

    rows = (
        BrRoleProfile.objects.filter(office__organization_id=organization_id)
        .values("office_id")
        .annotate(n=Count("pk"))
        .values_list("office_id", "n")
    )
    return dict(rows)


def holder_counts(organization_id: Any) -> dict[Any, int]:
    """How many different people hold a role of each office (the organogram box shows it)."""
    from django.db.models import Count

    from core.rbac.models import RoleAssignment

    rows = (
        RoleAssignment.objects.filter(
            is_active=True, br_acting__isnull=True, role__br_profile__office__organization_id=organization_id
        )
        .values("role__br_profile__office_id")
        .annotate(n=Count("user", distinct=True))
        .values_list("role__br_profile__office_id", "n")
    )
    return dict(rows)


def roles_by_user(user_ids: Collection[Any]) -> dict[Any, list[dict[str, str]]]:
    """Active roles of each user, without the posts they only act for: `{code, role_type, office}` (one query)."""
    from core.rbac.models import RoleAssignment

    out: dict[Any, list[dict[str, str]]] = {}
    rows = (
        RoleAssignment.objects.filter(
            user_id__in=list(user_ids), is_active=True, br_acting__isnull=True, role__br_profile__isnull=False
        )
        .select_related("role__br_profile__office")
        .order_by("role__code")
    )
    for a in rows:
        profile: BrRoleProfile = cast(
            Any, a.role
        ).br_profile  # a reverse one-to-one, typed differently by two stub versions
        out.setdefault(a.user_id, []).append(
            {"code": a.role.code, "role_type": profile.role_type, "office": profile.office.key}
        )
    return out


def role_holders(role: Any) -> list[dict[str, Any]]:
    """The people who hold `role`, and whoever acts for them now (`acting`): name, designation, mobile and e-mail from
    their employee record."""
    from core.rbac.models import RoleAssignment

    from . import holders

    given = RoleAssignment.objects.filter(role=role, is_active=True, br_acting__isnull=True, user__is_active=True)
    acting = set(holders.running().filter(assignment__role=role).values_list("person_id", flat=True))
    users = set(given.values_list("user_id", flat=True)) | acting
    rows = Employee.objects.filter(user__in=list(users)).select_related("designation").order_by("name_en")
    return [
        {
            "user_id": e.user_id, "employee_id": e.pk, "name_bn": e.name_bn, "name_en": e.name_en,
            "designation_bn": e.designation.name_bn, "designation_en": e.designation.name_en,
            "mobile": e.mobile, "email": e.email, "acting": e.user_id in acting,
        }
        for e in rows
    ]  # fmt: skip


# ---------------------------------------------------------------- mini HRM scope (1.4)
HRM_MANAGE, HRM_OWN = "br.hrm.manage", "br.hrm.manage_own"


def hrm_scope(user: User, organization: Organization) -> Scope:
    """What the person may manage in HRM: the union of what `br.hrm.manage` and `br.hrm.manage_own` reach."""
    return user_scope(user, organization, HRM_MANAGE).union(user_scope(user, organization, HRM_OWN))


def hrm_offices(user: User, organization: Organization) -> QuerySet[Office]:
    return offices_in_scope(organization, hrm_scope(user, organization))


def hrm_office_or_404(user: User, organization: Organization, key: str) -> Office:
    office = hrm_offices(user, organization).filter(key=key).first()
    if office is None:
        raise NotFoundError()
    return office


def employees_qs(user: User, organization: Organization) -> QuerySet[Employee]:
    return Employee.objects.filter(
        organization=organization, office__in=hrm_offices(user, organization)
    ).select_related("designation", "office", "gang", "user")


def sections_qs(user: User, organization: Organization) -> QuerySet[Section]:
    return Section.objects.filter(organization=organization, office__in=hrm_offices(user, organization)).select_related(
        "office"
    )


def gangs_qs(user: User, organization: Organization) -> QuerySet[Gang]:
    return Gang.objects.filter(organization=organization, office__in=hrm_offices(user, organization)).select_related(
        "office", "section"
    )


def user_person(user: User, organization: Organization) -> dict[str, str] | None:
    """The name of the person behind a login in both languages (None for a login without an employee record)."""
    found = Employee.objects.filter(organization=organization, user=user).first()
    return {"name_bn": found.name_bn, "name_en": found.name_en} if found else None
