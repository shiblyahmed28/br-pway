"""The daily list of all stock out for the AEN and SAEN (docs/WORKFLOW.md, "Direct stock out", extra check). The SSAE
can issue without a second person, so who is above the store reads every morning what left it the day before."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from django.utils import timezone

from apps.br_comms.models import Delivery
from apps.br_comms.notify.services import emit
from apps.br_org import holders
from apps.br_org import services as org_services
from apps.br_org.models import BrRoleProfile, Office
from core.common.digits import bangla_digits
from core.organizations.models import Organization

from . import services_out
from .models import BrIssueInfo, BrReqIssue

EVENT = "br.stock_out.daily"
READERS = ("AEN", "SAEN")
MAX_LINES = 40  # of one message; the reports page has them all


@dataclass(frozen=True)
class Out:
    office_id: Any
    at: datetime
    bn: str
    en: str


def _window(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=holders.DHAKA)
    return start, start + timedelta(days=1)


def outs(organization: Organization, day: date) -> list[Out]:
    """What left the stores on that day: direct stock outs and issues against a requisition, oldest first."""
    start, end = _window(day)
    found: list[Out] = []
    direct = BrIssueInfo.objects.filter(
        organization=organization, document__transaction__posted_at__gte=start, document__transaction__posted_at__lt=end
    ).select_related("document__transaction", "employee")
    for info in direct:
        said = services_out.summary(info)
        transaction = info.document.transaction
        assert transaction is not None and transaction.posted_at is not None
        found.append(
            Out(
                info.office_id, transaction.posted_at,
                f"{bangla_digits(info.challan_no)}, {said['who_bn']}: {said['all_bn']}",
                f"{info.challan_no}, {said['who_en']}: {said['all_en']}",
            )
        )  # fmt: skip
    offices = dict(
        Office.objects.filter(organization=organization, warehouse__isnull=False).values_list("warehouse_id", "pk")
    )
    asked = BrReqIssue.objects.filter(
        organization=organization, issue__transaction__posted_at__gte=start, issue__transaction__posted_at__lt=end
    ).select_related("issue__transaction", "requisition")
    for row in asked:
        transaction = row.issue.transaction
        assert transaction.posted_at is not None
        lines = list(transaction.lines.select_related("item", "item__base_uom").order_by("line_no"))
        bn, en = (
            services_out.item_words([(x.item, x.base_qty, x.item.base_uom.code) for x in lines], g)
            for g in ("bn", "en")
        )
        number = row.requisition.number
        found.append(
            Out(
                offices.get(row.requisition.warehouse_id), transaction.posted_at,
                f"{bangla_digits(row.challan_no)}, চাহিদাপত্র {bangla_digits(number)}: {bn}",
                f"{row.challan_no}, requisition {number}: {en}",
            )
        )  # fmt: skip
    return sorted(found, key=lambda x: x.at)


def _readers(office: Office, seen: dict[Any, bool]) -> list[Office]:
    """The offices above the store that have an AEN or SAEN post."""
    above = holders.chain(office)
    for x in above:
        if x.pk not in seen:
            seen[x.pk] = BrRoleProfile.objects.filter(office=x, post__in=READERS).exists()
    return [x for x in above if seen[x.pk]]


def _text(stores: dict[Any, Office], mine: list[Out], lang: str) -> str:
    rows: list[str] = []
    for pk in dict.fromkeys(x.office_id for x in mine):
        store = stores[pk]
        rows.append(store.name_bn if lang == "bn" else store.name_en or store.name_bn)
        rows += [f"- {getattr(x, lang)}" for x in mine if x.office_id == pk]
    if len(rows) > MAX_LINES:
        left = len(rows) - MAX_LINES
        more = f"… আরও {bangla_digits(str(left))} লাইন" if lang == "bn" else f"… {left} more lines"
        rows = [*rows[:MAX_LINES], more]
    return "\n".join(rows)


def send_daily_list(day: date | None = None) -> int:
    """One message for each office with an AEN or SAEN whose stores issued anything on `day` (yesterday). Safe to run
    twice: a list that was sent is not sent again. Returns how many lists went out."""
    day = day or timezone.localdate() - timedelta(days=1)
    organization = org_services.br_organization()
    found = [x for x in outs(organization, day) if x.office_id is not None]
    stores = {o.pk: o for o in Office.objects.filter(pk__in={x.office_id for x in found}).select_related("parent")}
    by_reader: dict[Any, list[Out]] = defaultdict(list)
    readers: dict[Any, Office] = {}
    seen: dict[Any, bool] = {}
    for store in stores.values():
        for reader in _readers(store, seen):
            readers[reader.pk] = reader
            by_reader[reader.pk] += [x for x in found if x.office_id == store.pk]
    sent = 0
    for pk, mine in by_reader.items():
        ref = ("br_store.dailyout", f"{day.isoformat()}:{pk}")
        if Delivery.objects.filter(event_code=EVENT, ref_type=ref[0], ref_id=ref[1]).exists():
            continue
        shown = day.strftime("%d/%m/%Y")
        emit(
            EVENT, office=readers[pk], actor=None, ref=ref,
            context={
                "day_bn": bangla_digits(shown), "day_en": shown,
                "count_bn": bangla_digits(str(len(mine))), "count_en": str(len(mine)),
                "list_bn": _text(stores, mine, "bn"), "list_en": _text(stores, mine, "en"),
            },
        )  # fmt: skip
        sent += 1
    return sent
