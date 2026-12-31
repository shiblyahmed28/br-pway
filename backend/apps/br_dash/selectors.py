"""br_dash: scope-aware KPIs for the dashboards (docs/modules/br_dash.md). Every number starts from the stores the
caller reaches (`br_store.selectors_stock.stores_in_reach`, which wraps core's scope); `?offices=` can only narrow
that. The stock figures come from the same `stock_view` the reports use, so a tile equals its report's total."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import quote

from django.core.cache import cache
from django.db.models import Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from apps.br_org import selectors as org_selectors
from apps.br_org.models import DashboardType, Office, OfficeStatus
from apps.br_reports.catalogue import Params
from apps.br_reports.models import MonthlyReturn, ReturnStatus
from apps.br_reports.reports_stock import dead_stock
from apps.br_store import selectors_inbox
from apps.br_store.selectors_stock import StockFilters, stock_view, stores_in_reach
from apps.br_transfer.models import TransferOrderInfo, TransferStage
from apps.inventory.models import InventoryMovement
from core.accounts.models import User
from core.organizations.models import Organization

from .models import DailySnapshot
from .services import day_movement, window_start

ZERO = Decimal("0")
TYPES = tuple(
    str(t)
    for t in (
        DashboardType.HQ,
        DashboardType.DEN,
        DashboardType.SUBDIV,
        DashboardType.INCHARGE,
        DashboardType.KEEPER,
        DashboardType.ADMIN,
    )
)
CACHE_SECONDS = 120


def allowed_types(user: User, organization: Organization) -> set[str]:
    """The dashboards this person may open: those of their roles (and Admin when they manage offices)."""
    from core.rbac import selectors as rbac_selectors

    types = {str(p.dashboard_type) for p in org_selectors.user_profiles(user, organization)}
    if rbac_selectors.has_permission(user, organization, "br.org.manage"):
        types.add(str(DashboardType.ADMIN))
    return types & set(TYPES)


def scope_offices(user: User, organization: Organization, wanted: list[str]) -> list[Office]:
    """The stores the caller reaches, narrowed by `?offices=` (keys). A key outside their reach is ignored: the filter
    is intersected with the scope and never widens it."""
    qs = stores_in_reach(user, organization)
    if wanted:
        qs = qs.filter(key__in=wanted)
    return list(qs.select_related("parent").order_by("key"))


def _ancestor(office: Office, level: str, everyone: dict[Any, Office]) -> Office | None:
    node: Office | None = office
    for _ in range(12):
        if node is None:
            return None
        if node.level.code == level:
            return node
        node = everyone.get(node.parent_id) if node.parent_id else None
    return None


def _link(report: str, **query: str) -> str:
    extra = "".join(f"&{k}={quote(str(v), safe='/')}" for k, v in query.items() if v)
    return f"/br/reports?open={report}{extra}"


def kpis(rows: list[dict[str, Any]], pending: int, transit: int, returns: tuple[int, int]) -> list[dict[str, Any]]:
    value = sum((r["value"] for r in rows), ZERO)
    return [
        {"key": "stock_value", "value": value, "link": _link("current_stock")},
        {"key": "lines", "value": len(rows), "link": _link("current_stock")},
        {
            "key": "below_reorder",
            "value": sum(1 for r in rows if r["below_reorder"]),
            "link": _link("reorder_out_of_stock", state="below"),
        },
        {
            "key": "out_of_stock",
            "value": sum(1 for r in rows if r["out_of_stock"]),
            "link": _link("reorder_out_of_stock", state="out"),
        },
        {"key": "pending", "value": pending, "link": "/br/approvals"},
        {"key": "in_transit", "value": transit, "link": _link("transfer_report", stage="IN_TRANSIT")},
        {"key": "returns", "value": returns[0], "of": returns[1], "link": "/br/monthly"},
    ]


def value_by_pool(rows: list[dict[str, Any]], organization: Organization | None = None) -> list[dict[str, Any]]:
    """Stock value per pool, with the pool's names from the master data (the code is the fallback)."""
    from apps.inventory.models import StockPool

    per: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for r in rows:
        per[r["pool"]] += r["value"]
    names = {}
    if organization is not None:
        names = {p.code: p for p in StockPool.objects.for_org(organization).filter(code__in=list(per))}
    return [
        {
            "pool": k, "value": v, "link": _link("current_stock", pool=k),
            "name_bn": (names[k].name_bn or names[k].name_en) if k in names else k,
            "name_en": names[k].name_en if k in names else k,
        }
        for k, v in sorted(per.items())
    ]  # fmt: skip


def reorder_list(rows: list[dict[str, Any]], limit: int = 15) -> list[dict[str, Any]]:
    low = [r for r in rows if r["below_reorder"] or r["out_of_stock"]]
    low.sort(key=lambda r: (not r["out_of_stock"], r["unrestricted"]))
    return [
        {
            k: r[k]
            for k in (
                "office",
                "office_name_bn",
                "office_name_en",
                "item_code",
                "item_name_bn",
                "item_name_en",
                "pool",
                "grade",
                "unrestricted",
                "reorder_level",
                "out_of_stock",
            )
        }
        for r in low[:limit]
    ]


def store_sparks(offices: list[Office], today: date, months: int = 6) -> dict[str, list[float]]:
    """Per store, the stock value at the last snapshot of each of the last months (one query), oldest first."""
    first = window_start(today, months)
    last: dict[tuple[str, int, int], tuple[date, Decimal]] = {}
    for key, day, value in DailySnapshot.objects.filter(
        office__in=offices, day__gte=first, day__lte=today, has_state=True
    ).values_list("office__key", "day", "value"):
        slot = (key, day.year, day.month)
        if slot not in last or day > last[slot][0]:
            last[slot] = (day, value)
    out: dict[str, list[float]] = {}
    for (key, _year, _month), (_day, value) in sorted(last.items(), key=lambda x: (x[0][0], x[0][1], x[0][2])):
        out.setdefault(key, []).append(float(value))
    return out


def ssae_table(rows: list[dict[str, Any]], offices: list[Office], today: date | None = None) -> list[dict[str, Any]]:
    per: dict[str, dict[str, Any]] = {
        o.key: {
            "office": o.key,
            "name_bn": o.name_bn,
            "name_en": o.name_en,
            "live": o.status == OfficeStatus.LIVE,
            "value": ZERO,
            "lines": 0,
            "below": 0,
            "out": 0,
            "spark": [],
        }
        for o in offices
    }
    if today is not None:
        for key, series in store_sparks(offices, today).items():
            per[key]["spark"] = series
    for r in rows:
        x = per[r["office"]]
        x["value"] += r["value"]
        x["lines"] += 1
        x["below"] += int(r["below_reorder"])
        x["out"] += int(r["out_of_stock"])
    return list(per.values())


def most_used(offices: list[Office], today: date, limit: int = 8) -> list[dict[str, Any]]:
    """The items most issued in the last 12 months, by issued quantity."""
    since = timezone.now() - timedelta(days=365)
    rows = (
        InventoryMovement.objects.filter(
            warehouse_id__in=[o.warehouse_id for o in offices],
            counts_on__gte=since.date(),
            txn__txn_type="ISSUE",
            txn__reversed_by__isnull=True,  # an issue that was reversed is not "used"
            qty_delta__lt=0,
        )
        .values("item__code", "item__name_bn", "item__name_en")
        .annotate(q=Sum("qty_delta"))
        .order_by("q")[:limit]
    )
    return [
        {
            "item_code": r["item__code"],
            "name_bn": r["item__name_bn"] or r["item__name_en"],
            "name_en": r["item__name_en"] or r["item__name_bn"],
            "qty": -r["q"],
            "link": _link(
                "item_issue_by_item", q=r["item__code"], **{"from": since.date().isoformat(), "to": today.isoformat()}
            ),
        }
        for r in rows
    ]


def trend(offices: list[Office], today: date, months: int = 12) -> list[dict[str, Any]]:
    """Receipts and issues per month in BDT, and the stock value at the last snapshot of each month.
    Summed in SQL; only the last state row of each store and month is read back (D-BR-069)."""
    first = window_start(today, months)
    rows = DailySnapshot.objects.filter(office__in=offices, day__gte=first, day__lte=today)
    per: dict[str, dict[str, Any]] = {}
    for m in (
        rows.annotate(m=TruncMonth("day"))
        .values("m")
        .annotate(r=Sum("receipts_value"), i=Sum("issues_value"))
        .order_by("m")
    ):  # BDT: quantities of different units cannot be added (D-BR-057)
        key = f"{m['m'].year}-{m['m'].month:02d}"
        per[key] = {"month": key, "receipts": m["r"] or ZERO, "issues": m["i"] or ZERO, "value": ZERO}
    last_state = (
        rows.filter(has_state=True)
        .annotate(m=TruncMonth("day"))
        .order_by("office_id", "m", "-day")
        .distinct("office_id", "m")
        .values("m", "value")
    )
    # Today has no snapshot before 01:00 tomorrow: its movements are read from the ledger.
    stored = set(rows.filter(day=today).values_list("office_id", flat=True))
    if fresh := [o for o in offices if o.pk not in stored]:
        key = f"{today.year}-{today.month:02d}"
        _, _, into, out = day_movement(fresh, today)
        if key in per or into or out:
            row = per.setdefault(key, {"month": key, "receipts": ZERO, "issues": ZERO, "value": ZERO})
            row["receipts"] += into
            row["issues"] += out
    for s in last_state:
        per[f"{s['m'].year}-{s['m'].month:02d}"]["value"] += s["value"]
    return [per[k] for k in sorted(per)]


OWES_RETURN = (OfficeStatus.LIVE,)  # D-BR-048 (15); a store that is not live has nothing to report


def returns_status(offices: list[Office], organization: Organization, today: date) -> dict[str, Any]:
    """Last month's returns of these stores: how many are in (submitted or locked) of how many stores."""
    last = today.replace(day=1) - timedelta(days=1)
    rows = list(
        MonthlyReturn.objects.filter(
            organization=organization, office__in=offices, year=last.year, month=last.month
        ).select_related("office")
    )
    done = sum(1 for r in rows if r.status in (ReturnStatus.SUBMITTED, ReturnStatus.LOCKED))
    return {
        "month": f"{last.year}-{last.month:02d}",
        "submitted": done,
        "of": sum(1 for o in offices if o.status in OWES_RETURN),
        "late": sum(1 for r in rows if r.status == ReturnStatus.NOT_SUBMITTED),
        "link": "/br/monthly",
    }


OPEN_RETURN = (ReturnStatus.DRAFT, ReturnStatus.CHECKED, ReturnStatus.NOT_SUBMITTED, ReturnStatus.REOPENED)


def return_alerts(offices: list[Office], organization: Organization, today: date) -> list[dict[str, Any]]:
    """For the store roles' banner: the returns of these stores that still wait for a check or a submit."""
    rows = (
        MonthlyReturn.objects.filter(organization=organization, office__in=offices, status__in=OPEN_RETURN)
        .select_related("office")
        .order_by("year", "month", "office__key")[:5]
    )
    return [
        {
            "id": str(r.pk),
            "office": r.office.key,
            "name_bn": r.office.name_bn,
            "name_en": r.office.name_en,
            "month": f"{r.year}-{r.month:02d}",
            "status": r.status,
            "due_on": r.due_on.isoformat() if r.due_on else "",
            "late": bool(r.due_on and r.due_on < today),
            "link": "/br/monthly",
        }
        for r in rows
    ]


def returns_by_den(offices: list[Office], organization: Organization, today: date) -> list[dict[str, Any]]:
    """For the HQ dashboard: the same count per division (DEN)."""
    everyone = {o.pk: o for o in Office.objects.filter(organization=organization).select_related("level")}
    groups: dict[Any, list[Office]] = defaultdict(list)
    for o in offices:
        den = _ancestor(everyone[o.pk], "DIV", everyone)
        if den is not None:
            groups[den.pk].append(o)
    out = []
    for den_pk, stores in groups.items():
        out.append(
            {
                "den": everyone[den_pk].key,
                "name_en": everyone[den_pk].name_en,
                "name_bn": everyone[den_pk].name_bn,
                **returns_status(stores, organization, today),
            }
        )
    return sorted(out, key=lambda r: r["den"])


def value_by_level(rows: list[dict[str, Any]], organization: Organization, level: str) -> list[dict[str, Any]]:
    everyone = {o.pk: o for o in Office.objects.filter(organization=organization).select_related("level")}
    keyed = {o.key: o for o in everyone.values()}
    per: dict[Any, Decimal] = defaultdict(lambda: ZERO)
    loose = ZERO  # a store with no office above it at this level
    for r in rows:
        top = _ancestor(keyed[r["office"]], level, everyone)
        if top is not None:
            per[top.pk] += r["value"]
        else:
            loose += r["value"]
    out = sorted(
        (
            {"code": everyone[k].key, "name_bn": everyone[k].name_bn, "name_en": everyone[k].name_en, "value": v}
            for k, v in per.items()
        ),
        key=lambda x: str(x["code"]),
    )
    if loose:  # the parts must add up to the whole
        out.append({"code": "", "name_bn": "অনির্ধারিত", "name_en": "Unassigned", "value": loose})
    return out


def transfers_in_transit(offices: list[Office]) -> int:
    ids = [o.pk for o in offices]
    return (
        TransferOrderInfo.objects.filter(stage=TransferStage.IN_TRANSIT, destination_id__in=ids).count()
        + TransferOrderInfo.objects.filter(stage=TransferStage.IN_TRANSIT, source_id__in=ids)
        .exclude(destination_id__in=ids)
        .count()
    )


def pending_tasks(user: User, organization: Organization, limit: int = 8) -> dict[str, Any]:
    rows = selectors_inbox.inbox(user, organization)
    items = [
        {
            "title_bn": f"{r['type_name_bn']} {r['number']}".strip(),
            "title_en": f"{r['type_name_en']} {r['number']}".strip(),
            "detail_bn": r["detail_bn"],
            "detail_en": r["detail_en"],
            "link": f"/br/approvals?id={r['id']}",
        }
        for r in rows[:limit]
    ]
    return {"count": len(rows), "items": items, "link": "/br/approvals"}


def failed_logins(organization: Organization) -> int:
    from core.audit.models import LoginEvent
    from core.organizations.models import OrganizationMembership

    members = OrganizationMembership.objects.filter(organization=organization).values("user_id")
    since = timezone.now() - timedelta(hours=24)
    return LoginEvent.objects.filter(event_type="LOGIN_ERROR", at__gte=since, user_id__in=members).count()


def failed_logins_unknown() -> int:
    """Failed sign-ins in the last day with a username nobody has (D-BR-048 (17)): the mark of password guessing."""
    from core.audit.models import LoginEvent

    since = timezone.now() - timedelta(hours=24)
    return LoginEvent.objects.filter(event_type="LOGIN_ERROR", at__gte=since, user_id__isnull=True).count()


def admin_widgets(user: User, organization: Organization) -> dict[str, Any]:
    from apps.br_comms.models import Delivery, DeliveryStatus
    from apps.masterdata.models import Item
    from core.audit import selectors as audit_selectors
    from core.audit.models import AuditLog
    from core.organizations.models import OrganizationMembership
    from core.rbac.models import Role
    from core.rbac.selectors import has_permission

    can_see_log = has_permission(user, organization, "audit.log.view")  # the tail shows what the log screen shows
    tail: list[Any] = []
    if can_see_log:
        log = AuditLog.objects.filter(organization=organization)
        scope = org_selectors.user_scope(user, organization, "audit.log.view")
        if not scope.everything:  # narrowed by org unit, like the log screen (S2, D-BR-068)
            log = log.filter(actor_id__in=audit_selectors.visible_person_ids(user, organization, scope))
        tail = list(log.order_by("-at")[:8])
    return {
        "offices": Office.objects.filter(organization=organization, status=OfficeStatus.LIVE).count(),
        "users": OrganizationMembership.objects.filter(organization=organization, user__is_active=True).count(),
        "roles": Role.objects.filter(organization=organization).count(),
        "items": Item.objects.filter(organization=organization).count(),
        "deliveries_failed": Delivery.objects.filter(
            status=DeliveryStatus.FAILED, office__organization=organization
        ).count(),
        # the last 24 hours, for people of this organization, and only for who may read the login history
        "failed_logins_unknown": (
            failed_logins_unknown() if has_permission(user, organization, "audit.login.view") else None
        ),
        "failed_logins": (
            failed_logins(organization) if has_permission(user, organization, "audit.login.view") else None
        ),
        "audit_tail": [{"at": a.at, "action": a.action, "object_type": a.object_type} for a in tail],
    }


def _narrow(node: Any, office: str) -> None:
    """Add `&office=<key>[,<key>]` to every report link in the result, so a tile and its report agree."""
    if isinstance(node, dict):
        for k, v in node.items():
            if (k == "link" or k.endswith("_link")) and isinstance(v, str) and v.startswith("/br/reports?"):
                node[k] = f"{v}&office={office}"
            else:
                _narrow(v, office)
    elif isinstance(node, list):
        for v in node:
            _narrow(v, office)


WIDGETS: dict[str, tuple[str, ...]] = {
    "HQ": (
        "kpis",
        "trend",
        "by_pool",
        "by_zone",
        "by_den",
        "stores",
        "top_used",
        "dead_stock",
        "returns_by_den",
        "pending",
        "reorder",
    ),
    "DEN": ("kpis", "trend", "by_pool", "top_used", "dead_stock", "stores", "returns", "pending", "reorder"),
    "SUBDIV": ("kpis", "trend", "by_pool", "stores", "top_used", "dead_stock", "returns", "pending", "reorder"),
    "INCHARGE": ("kpis", "alerts", "trend", "by_pool", "top_used", "pending", "reorder"),
    "KEEPER": ("kpis", "alerts", "trend", "by_pool", "top_used", "pending", "reorder"),
    "ADMIN": ("admin", "pending", "reorder"),
}


def version(organization: Organization) -> int:
    """Changes whenever a posting, an approval or a return moves numbers, so a cached dashboard is dropped at once
    (D-BR-048 (17))."""
    return int(cache.get_or_set(f"br-dash-ver:{organization.pk}", 1, None) or 1)


def bump(organization_id: Any) -> None:
    key = f"br-dash-ver:{organization_id}"
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 2, None)


def dashboard(user: User, organization: Organization, kind: str, wanted: list[str]) -> dict[str, Any]:
    """The widgets of one dashboard type for the caller, cached for a short time per (person, scope, offices, day)."""
    from core.rbac.selectors import has_permission

    offices = scope_offices(user, organization, wanted)
    today = timezone.localdate()
    picked = bool(offices) and (bool(wanted) or len(offices) == 1)
    scope = hashlib.sha1(",".join(sorted(o.key for o in offices)).encode()).hexdigest()[:12]  # noqa: S324
    gates = "".join(  # a revoked permission changes the key at once (N8): the 2-minute cache cannot show its widgets
        "1" if has_permission(user, organization, code) else "0"
        for code in ("audit.log.view", "audit.login.view", "br.org.manage")
    )
    gates += str(int(picked))  # the links differ, so the cached answer does too
    key = f"br-dash:{organization.pk}:{version(organization)}:{user.pk}:{kind}:{scope}:{gates}:{today.isoformat()}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    rows = stock_view(user, organization, StockFilters(offices=[o.key for o in offices])) if offices else []
    pending = pending_tasks(user, organization)
    want = WIDGETS[kind]
    out: dict[str, Any] = {
        "type": kind,
        "offices": [{"key": o.key, "name_bn": o.name_bn, "name_en": o.name_en} for o in offices],
        "day": today.isoformat(),
    }
    returns = returns_status(offices, organization, today)
    if "kpis" in want:
        out["kpis"] = kpis(rows, pending["count"], transfers_in_transit(offices), (returns["submitted"], returns["of"]))
    if "trend" in want:
        out["trend"] = trend(offices, today)
    if "by_pool" in want:
        out["by_pool"] = value_by_pool(rows, organization)
    if "by_zone" in want:
        out["by_zone"] = value_by_level(rows, organization, "ZONE")
    if "by_den" in want:
        out["by_den"] = value_by_level(rows, organization, "DIV")
    if "top_used" in want:
        out["top_used"] = most_used(offices, today)
    if "dead_stock" in want and not offices:
        out["dead_stock"] = {"count": 0, "value": ZERO, "items": [], "link": _link("dead_stock")}
    if "dead_stock" in want and offices:
        table = dead_stock(user, organization, Params(offices=[o.key for o in offices]), stock_rows=rows)
        out["dead_stock"] = {
            "count": len(table.rows),
            "value": table.totals.get("value", ZERO),
            "items": [
                {
                    "office": r["office"],
                    "office_name_bn": r["office_name_bn"],
                    "office_name_en": r["office_name_en"],
                    "item_code": r["item_code"],
                    "name_bn": r["item_name_bn"],
                    "name_en": r["item_name_en"],
                    "pool": r["pool"],
                    "grade": r["grade"],
                    "months": r["months"],
                    "value": r["value"],
                }
                for r in table.rows[:8]
            ],
            "link": _link("dead_stock"),
        }
    if "stores" in want:
        out["stores"] = ssae_table(rows, offices, today)
    if "alerts" in want:
        out["alerts"] = return_alerts(offices, organization, today)
    if "returns" in want:
        out["returns"] = returns
    if "returns_by_den" in want:
        out["returns_by_den"] = returns_by_den(offices, organization, today)
    if "pending" in want:
        out["pending"] = pending
    if "reorder" in want:
        out["reorder"] = reorder_list(rows)
        out["reorder_link"] = _link("reorder_out_of_stock")
    if "admin" in want:
        out["admin"] = admin_widgets(user, organization)
    if picked:  # a tile of the chosen stores opens the report of those stores
        _narrow(out, ",".join(o.key for o in offices))
    cache.set(key, out, CACHE_SECONDS)
    return out
