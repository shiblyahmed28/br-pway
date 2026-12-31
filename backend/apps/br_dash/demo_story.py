# ruff: noqa: E501
"""Three months of demonstration history for the BR stores (10.1, D-BR-099): opening stock, then receipts and issues on
working days, a few transfers and purchase requisitions, and the monthly returns, ending on the quantities the demo
story needs (docs/REQUIREMENTS.md section 2).

Everything goes through the services the screens use; only the clock is set back (core's `as_of`, for seeders only).
Every store has its own random numbers with a fixed seed, so every run tells the same story, in whatever order the
stores are told. Nothing here sends an e-mail or an SMS. The rates are invented: BR's figures come with the opening
stock of each store."""

from __future__ import annotations

import calendar
import logging
import random
from collections import defaultdict
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from functools import partial
from typing import Any
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models.expressions import DatabaseDefault
from django.db.models.signals import pre_save
from django.db.utils import OperationalError
from django.utils import timezone

from apps.br_comms.notify.services import quiet
from apps.br_items import services_opening
from apps.br_items.models import BrItemProfile, OpeningSession, ReorderLevel
from apps.br_org import services as org_services
from apps.br_org.demo_cast import MATE, cast
from apps.br_org.models import Employee, Office, OfficeLevel, OfficeStatus
from apps.br_org.seeds import load_organogram_file
from apps.br_purchase import services as purchase
from apps.br_reports import services as returns
from apps.br_store import services_in, services_out, services_req
from apps.br_store.models import WorkType
from apps.br_transfer import services as transfer
from apps.br_transfer import services_arrival, services_send
from apps.inventory.models import InventoryTransaction, ItemPool, StockPool
from apps.masterdata import selectors as masterdata
from apps.masterdata.models import Item
from core.accounts.models import User
from core.common.seeding import as_of
from core.organizations.models import Organization

from .services import snapshot_office

logger = logging.getLogger(__name__)
DHAKA = ZoneInfo("Asia/Dhaka")
SEED = 101
RETRY = ("40P01", "40001")  # a deadlock or a serialization failure: two stores posted the same item at once

# The story's items by Bangla name: (short name, demo rate, issued per month at Cumilla)
ERC, LINER, PLATE, BOLT = (
    "ইলাস্টিক রেল ক্লিপ ৯০ পাঃ এ",
    "জি এফ এন লাইনার ৯০ পাঃ এ",
    "ফিস প্লেট ৭৫ পাঃ এ",
    "ফিস বোল্টস ৭৫ পাঃ এ",
)
STORY_RATES = {ERC: 95, LINER: 42, PLATE: 1450, BOLT: 85}
# part in the story -> item -> (quantity today, issued in a month, reorder level): docs/REQUIREMENTS.md section 2, step 7
MAIN, HELPER, OUTSIDER = "main", "helper", "outsider"
FIXED: dict[str, dict[str, tuple[int, int, int]]] = {
    MAIN: {ERC: (1850, 900, 3000), LINER: (1620, 700, 2000), PLATE: (12, 14, 40), BOLT: (460, 120, 200)},
    HELPER: {ERC: (9400, 800, 3000), LINER: (7100, 600, 2000), PLATE: (184, 10, 60), BOLT: (900, 90, 200)},
    OUTSIDER: {ERC: (5200, 500, 3000), LINER: (3900, 400, 2000), PLATE: (75, 8, 40), BOLT: (300, 60, 200)},
}
VOLUME = {MAIN: 170, HELPER: 150, OUTSIDER: 110}  # issue lines a month; the other stores draw theirs from 40 to 220
# demo rate range and usual issue quantity by category
RATES = {"PW-FAST": (15, 140, 60), "PW-FISH": (60, 1500, 12), "PW-MISC": (40, 900, 10), "PW-PNC": (900, 18000, 2),
         "PW-RAIL": (90, 420, 20), "PW-SLPR": (900, 3400, 8)}  # fmt: skip
WORK_TEXT = ("অকেজো মালামাল বদলী", "মিসিং ফিটিংস পূরণ", "নিয়মিত লাইন রক্ষণাবেক্ষণ", "জয়েন্ট মেরামত")


def part(office_key: str) -> str:
    """The part an office plays in the story, or an empty text."""
    who = cast()
    return {who.main_key: MAIN, who.helper_key: HELPER, who.outsider_key: OUTSIDER}.get(office_key, "")


def _stamp(sender: Any, instance: Any, **_: Any) -> None:
    """A new row gets the story's time: its creation time is otherwise the database's own clock."""
    if instance._state.adding:
        for name in ("created_at", "updated_at", "at"):
            if isinstance(getattr(instance, name, None), DatabaseDefault):
                setattr(instance, name, timezone.now())


@contextmanager
def past(moment: datetime) -> Iterator[None]:
    """Write as if it were `moment`: the clock of the services, and the creation time of the rows."""
    pre_save.connect(_stamp, dispatch_uid="br-demo-story")
    try:
        with as_of(moment):
            yield
    finally:
        pre_save.disconnect(dispatch_uid="br-demo-story")


@dataclass
class Move:
    """One document of the plan: `kind` issue or receipt, its lines `(key, quantity)`."""

    at: datetime
    kind: str
    lines: list[tuple[tuple[Any, str], int]]


@dataclass
class Plan:
    items: dict[tuple[Any, str], Item]  # (item id, pool code)
    opening: dict[tuple[Any, str], int]
    levels: dict[tuple[Any, str], int]
    moves: list[Move] = field(default_factory=list)


def month_starts(today: date, months: int = 3) -> list[date]:
    """The first day of each month of the history, the current month last."""
    index = today.year * 12 + today.month - 1
    return [date(n // 12, n % 12 + 1, 1) for n in range(index - months, index + 1)]


def _moment(day: date, hour: int = 10, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=DHAKA)


def _working_days(first: date, last: date) -> list[date]:
    days = (first + timedelta(days=n) for n in range((last - first).days + 1))
    return [d for d in days if d.weekday() not in (4, 5)]  # not Friday or Saturday


class Story:
    def __init__(self, today: date | None = None, months: int | None = None) -> None:
        self.organization: Organization = org_services.br_organization()
        self.today = today or timezone.localdate()
        self.starts = month_starts(self.today, cast().months if months is None else months)
        boss = User.objects.filter(is_super_admin=True, is_active=True).order_by("created_at").first()
        assert boss is not None
        self.boss = boss
        self.users = {u.username: u for u in User.objects.filter(username__in=self._names())}
        self.work_types = list(WorkType.objects.filter(organization=self.organization, is_active=True).order_by("sort"))
        self.ft_in = set(masterdata.ft_in_unit_codes(self.organization))
        pools = {p.pk: p.code for p in StockPool.objects.for_org(self.organization)}
        self.pools: dict[Any, list[str]] = defaultdict(list)
        for item_id, pool_id in ItemPool.objects.filter(organization=self.organization).values_list(
            "item_id", "pool_id"
        ):
            self.pools[item_id].append(pools[pool_id])
        self.items = list(
            Item.objects.filter(organization=self.organization, is_active=True, category__code__in=list(RATES))
            .exclude(name_en__startswith="E2E").select_related("base_uom", "category").order_by("code")
        )  # fmt: skip

    @staticmethod
    def _names() -> list[str]:
        who = cast()
        return [*who.players, *(who.user(post, code) for code in who.stores for post in ("sk", "ssae"))]

    # ------------------------------------------------------------ who, how much, at what rate
    def actor(self, office: Office, post: str) -> User:
        """The store's own person where the demo has one, else the system administrator."""
        return self.users.get(f"{post}.{office.key.rsplit('-', 1)[-1].lower()}", self.boss)

    def rate(self, item: Item) -> int:
        if item.name_bn in STORY_RATES:
            return STORY_RATES[item.name_bn]
        low, high, _ = RATES[item.category.code]
        return random.Random(f"{SEED}-rate-{item.code}").randint(low, high)  # noqa: S311

    def pool_of(self, item: Item) -> str:
        allowed = self.pools.get(item.pk, [])
        return next((p for p in ("PET", "IMP", "CON", "RLF", "SAR") if p in allowed), "PET")

    def qty(self, item: Item, qty: int) -> str:
        return f"{qty}'-0\"" if item.base_uom.code in self.ft_in else str(qty)

    # ------------------------------------------------------------ the plan of one store
    def plan(self, office: Office) -> Plan:
        """What the store receives and issues, day by day. The opening stock is worked out backwards, so that no issue
        is ever short and today's quantity is the wanted one."""
        rng = random.Random(f"{SEED}-{office.key}")  # noqa: S311
        fixed = FIXED.get(part(office.key), {})
        story = {i.name_bn: i for i in self.items if i.name_bn in STORY_RATES}
        others = [i for i in self.items if i.name_bn not in STORY_RATES]
        chosen = rng.sample(others, min(len(others), rng.randint(26, 44)))
        lines_a_month = (
            cast().lines_a_month
            or VOLUME.get(part(office.key))
            or min(220, max(40, int(rng.lognormvariate(3.95, 0.5))))
        )

        plan = Plan({}, {}, {})
        wanted: dict[tuple[Any, str], int] = {}
        usual: dict[tuple[Any, str], int] = {}
        low: set[tuple[Any, str]] = set()
        idle: set[tuple[Any, str]] = set()
        for item in chosen:
            key = (item.pk, self.pool_of(item))
            plan.items[key] = item
            usual[key] = RATES[item.category.code][2]
            wanted[key] = usual[key] * rng.randint(8, 30)
            plan.levels[key] = usual[key] * rng.randint(4, 7)
            draw = rng.random()
            if draw < 0.16:  # runs low: below its level, and one in four of these is used up
                low.add(key)
                wanted[key] = 0 if draw < 0.04 else plan.levels[key] * rng.randint(20, 85) // 100
            elif draw < 0.30:
                idle.add(key)  # never asked for: the dead stock of the dashboards
        for name, item in story.items():
            key = (item.pk, self.pool_of(item))
            plan.items[key] = item
            if name in fixed:
                wanted[key], monthly, plan.levels[key] = fixed[name]
            else:
                scale = rng.uniform(0.3, 1.3)
                monthly, plan.levels[key] = (max(2, int(x * scale)) for x in fixed_default(name))
                wanted[key] = int(plan.levels[key] * rng.uniform(0.6, 3.0))
            usual[key] = max(1, monthly // 6)
            low.add(key)  # no receipts: today's figure is exact

        busy = [k for k in plan.items if k not in idle]
        used: dict[tuple[Any, str], int] = defaultdict(int)
        for start in self.starts:
            last = date(start.year, start.month, calendar.monthrange(start.year, start.month)[1])
            days = _working_days(start + timedelta(days=1), min(last, self.today - timedelta(days=1)))
            full = len(_working_days(start + timedelta(days=1), last))
            left = lines_a_month * len(days) // max(full, 1)
            while left > 0:
                keys = rng.sample(busy, min(len(busy), rng.randint(5, 14), left))
                left -= len(keys)
                plan.moves.append(Move(
                    _moment(rng.choice(days), rng.randint(9, 15), rng.randint(0, 59)), "issue",
                    [(k, max(1, int(usual[k] * rng.uniform(0.3, 1.5)))) for k in sorted(keys, key=str)],
                ))  # fmt: skip
            fed = [k for k in busy if k not in low]
            for _ in range(2 if len(days) > 8 else 1 if days else 0):
                keys = rng.sample(fed, min(len(fed), rng.randint(5, 9)))
                plan.moves.append(Move(
                    _moment(rng.choice(days), 9, rng.randint(0, 59)), "receipt",
                    [(k, usual[k] * rng.randint(3, 9)) for k in sorted(keys, key=str)],
                ))  # fmt: skip
        plan.moves.sort(key=lambda m: (m.at, m.kind))

        running: dict[tuple[Any, str], int] = defaultdict(int)
        lowest: dict[tuple[Any, str], int] = defaultdict(int)
        for move in plan.moves:
            for key, qty in move.lines:
                running[key] += qty if move.kind == "receipt" else -qty
                lowest[key] = min(lowest[key], running[key])
                used[key] += qty
        for key in plan.items:
            plan.opening[key] = max(wanted[key] - running[key], -lowest[key])
        return plan

    # ------------------------------------------------------------ telling it
    def tell(self, office: Office) -> int:
        """The whole history of one store. Returns how many documents were made."""
        plan = self.plan(office)
        first = self.starts[0]

        def opening() -> None:
            with quiet(), past(_moment(first, 8)), transaction.atomic():
                self._levels(office, plan)
                self._open(office, plan)

        def send_return(month: tuple[int, int]) -> None:
            with transaction.atomic():
                self._return(office, *month)

        _again(opening)
        made = 0
        months = {(m.year, m.month): m for m in self.starts}
        done: set[tuple[int, int]] = set()
        for move in plan.moves:
            month = (move.at.year, move.at.month)
            for earlier in sorted(k for k in months if k < month and k not in done):
                _again(partial(send_return, earlier))
                done.add(earlier)
            _again(partial(self._post, office, plan, move))
            made += 1
        for earlier in sorted(k for k in months if k < (self.today.year, self.today.month) and k not in done):
            _again(partial(send_return, earlier))
        return made

    def _levels(self, office: Office, plan: Plan) -> None:
        pools = {p.code: p for p in StockPool.objects.for_org(self.organization)}
        for (item_id, pool), level in plan.levels.items():
            ReorderLevel.objects.get_or_create(
                organization=self.organization, item_id=item_id, pool=pools[pool], office=office,
                defaults={"level": Decimal(level), "created_by": self.boss, "updated_by": self.boss},
            )  # fmt: skip

    def _open(self, office: Office, plan: Plan) -> None:
        rows = [
            {"item": str(key[0]), "pool": key[1], "grade": "NEW", "qty": self.qty(plan.items[key], qty), "unit_rate": str(self.rate(plan.items[key]))}
            for key, qty in plan.opening.items() if qty > 0
        ]  # fmt: skip
        services_opening.save_lines(self.actor(office, "sk"), self.organization, office, rows)
        services_opening.post(self.boss, self.organization, OpeningSession.objects.get(office=office))

    def _post(self, office: Office, plan: Plan, move: Move) -> None:
        keeper = self.actor(office, "sk")
        lines = [
            {"item": str(k[0]), "pool": k[1], "grade": "NEW", "qty": self.qty(plan.items[k], qty), "rate": str(self.rate(plan.items[k]))}
            for k, qty in move.lines
        ]  # fmt: skip
        with quiet(), past(move.at), transaction.atomic():
            if move.kind == "receipt":
                self.receive(
                    office,
                    {"kind": "DIRECT", "header": {"from_whom": "প্রধান সরঞ্জাম নিয়ন্ত্রক, পাহাড়তলী"}, "lines": lines},
                )
            else:
                rng = random.Random(f"{SEED}-{office.key}-{move.at.isoformat()}")  # noqa: S311
                self.hand_out(office, keeper, lines, rng)

    def receive(self, office: Office, data: dict[str, Any]) -> Any:
        """A receipt that is over: written by the Store In-Charge, no approval step is left open."""
        return services_in.receipt_of_the_past(self.actor(office, "ssae"), self.organization, office, data)

    def hand_out(
        self, office: Office, actor: User, lines: list[dict[str, Any]], rng: random.Random, **work: Any
    ) -> Any:
        """A direct stock out that is over: to the first person of a gang where the store has one."""
        gang = Employee.objects.filter(organization=self.organization, office=office, gang__isnull=False, is_active=True).order_by("name_en").first()  # fmt: skip
        work_type = rng.choice(self.work_types[:4])
        section = gang.gang if gang else None
        said: dict[str, Any] = {"work_type": str(work_type.pk), "description": rng.choice(WORK_TEXT), "line_side": [rng.choice(("Up", "Down"))]}  # fmt: skip
        if section is not None and section.km_from is not None and section.km_to is not None:
            said |= {"km_from": str(section.km_from), "km_to": str(section.km_to)}
        receiver = {"kind": "GANG_MEMBER", "employee": str(gang.pk)} if gang else {"kind": "OFFICE_USE"}
        return services_out.issue_of_the_past(
            actor, self.organization, office,
            {"receiver": receiver, "work": said | work, "lines": lines, "request_via": rng.choice(("PHONE", "IN_PERSON"))},
        )  # fmt: skip

    # ------------------------------------------------------------ monthly returns
    def _return(self, office: Office, year: int, month: int) -> None:
        """Last month's return: drafted on the 1st, checked and submitted in the days after. Of the newest one Cumilla's
        stays a draft and a few stores have not sent theirs (demo story, step 9)."""
        following = date(year + month // 12, month % 12 + 1, 1)
        newest = (following.year, following.month) == (self.today.year, self.today.month)
        with quiet(), past(_moment(following, 6)):
            returns.draft_all(following, office=office)
        ret = returns.MonthlyReturn.objects.get(organization=self.organization, office=office, year=year, month=month)
        rng = random.Random(f"{SEED}-return-{office.key}-{month}")  # noqa: S311
        if newest and part(office.key) == MAIN:
            return
        when = _moment(following + timedelta(days=rng.randint(1, 14)), 11)
        if (newest and rng.random() < 0.15) or when >= _moment(self.today, 0):
            if ret.due_on and ret.due_on < self.today:  # late, as the nightly job after the due date marks it
                with quiet(), past(_moment(ret.due_on + timedelta(days=1), 1)):
                    returns.sweep_due(self.today, office=office)
            return
        with quiet(), past(when):
            keeper = self.actor(office, "sk")
            returns.check(keeper, self.organization, ret.pk)
            returns.submit(self.actor(office, "ssae"), self.organization, ret.pk)

    # ------------------------------------------------------------ what happens between offices
    def scenes(self) -> None:
        """Cumilla's open work for the demo: requisitions of the mate, transfers from Laksam, purchase requisitions, a
        recovery still expected. All in the last days, in the month that no return has locked."""
        need = set(cast().players)
        cml = Office.objects.filter(organization=self.organization, key=cast().main_key).first()
        lkm = Office.objects.filter(organization=self.organization, key=cast().helper_key).first()
        if cml is None or lkm is None or not need <= set(self.users):
            return
        spare, asked = self._common_item(cml, lkm)
        with quiet(channels_only=True):
            self._requisitions(cml)
            self._transfers(cml, spare, asked)
            self._purchases(cml)
            self._recovery(cml)

    def _ago(self, days: int, hour: int = 10) -> datetime:
        """That many days back, but never before this month: the month before may be locked."""
        first = date(self.today.year, self.today.month, 1)
        moment = _moment(max(self.today - timedelta(days=days), first), hour)
        return min(moment, timezone.now().astimezone(DHAKA) - timedelta(minutes=10))

    def _held(self, office: Office, *, least: int) -> list[tuple[Item, str]]:
        """Items (never the story's own) of which the store has at least this many to give."""
        plan = self.plan(office)
        left = dict(plan.opening)
        for move in plan.moves:
            for key, qty in move.lines:
                left[key] += qty if move.kind == "receipt" else -qty
        return [
            (plan.items[k], k[1]) for k, q in sorted(left.items(), key=lambda x: plan.items[x[0]].code)
            if q - plan.levels[k] >= least and plan.items[k].name_bn not in STORY_RATES
            and plan.items[k].base_uom.code not in self.ft_in
        ]  # fmt: skip

    def _common_item(self, short: Office, holder: Office) -> tuple[tuple[Item, str], tuple[Item, str]]:
        rows = self._held(holder, least=30)
        return rows[0], rows[1]

    def _requisitions(self, cml: Office) -> None:
        who = cast()
        mate, keeper, incharge = (
            self.users[MATE],
            self.users[who.user("sk", who.main)],
            self.users[who.user("ssae", who.main)],
        )
        person = Employee.objects.get(user=mate)
        items = [i for i, _ in self._held(cml, least=20)]
        org = self.organization

        def ask(item: Item, qty: int, note: str) -> Any:
            return services_req.send_new(mate, org, cml, {
                "via": "APP", "gang": str(person.gang_id), "requester": str(person.pk), "collector": str(person.pk),
                "work": {"work_type": str(self.work_types[2].pk), "line_side": ["Up"], "description": note},
                "lines": [{"item": str(item.pk), "qty": str(qty)}],
            })  # fmt: skip

        with past(self._ago(9)):
            finished = ask(items[0], 10, WORK_TEXT[2])
        with past(self._ago(8)):
            services_req.approve(incharge, org, finished.pk)
            services_req.issue_of_the_past(keeper, org, finished.pk)
        with past(self._ago(3)):
            ready = ask(items[1], 8, WORK_TEXT[3])
        with past(self._ago(2)):
            services_req.approve(incharge, org, ready.pk)  # waits for the keeper to hand it out
        with past(self._ago(1)):
            ask(items[2], 6, WORK_TEXT[1])  # waits for the In-Charge

    def _transfers(self, cml: Office, first: tuple[Item, str], second: tuple[Item, str]) -> None:
        who = cast()
        org, aen = self.organization, self.users[who.aen]
        sender, taker = self.users[who.user("ssae", who.helper)], self.users[who.user("ssae", who.main)]
        carrier = str(Employee.objects.get(user=self.users[who.user("sk", who.helper)]).pk)

        def send(row: tuple[Item, str], qty: int, days: int) -> Any:
            item, pool = row
            with past(self._ago(days)):
                request = transfer.create_request(taker, org, cml, {"reason": "মজুদ কম", "lines": [{"item": str(item.pk), "pool": pool, "grade": "NEW", "qty": str(qty)}]})  # fmt: skip
            with past(self._ago(days - 1)):
                line = {"request_line": str(request.lines.get().pk), "qty": str(qty)}
                order = transfer.order(
                    aen, org, request.pk, {"source": who.helper_key, "lines": [line], "carrier": carrier}
                )
                return services_send.dispatch_of_the_past(sender, org, order.pk)

        done = send(first, 20, 12)
        with past(self._ago(9)):
            if not done.inspection_required:
                counted = [{"line": str(x.pk), "qty_good": str(x.qty)} for x in done.lines.all()]
                services_arrival.receive(taker, org, done.pk, {"lines": counted})
        send(second, 15, 3)  # on the road to Cumilla

    def _purchases(self, cml: Office) -> None:
        who = cast()
        org, incharge = self.organization, self.users[who.user("ssae", who.main)]
        rows = self._held(cml, least=1)

        def raise_pr(row: tuple[Item, str], qty: int, why: str) -> Any:
            item, pool = row
            pr = purchase.create(incharge, org, cml, {"justification": why, "lines": [{"item": str(item.pk), "pool": pool, "qty": str(qty), "est_rate": str(self.rate(item))}]})  # fmt: skip
            return purchase.submit(incharge, org, pr.pk)

        with past(self._ago(14)):
            waiting = raise_pr(rows[-1], 40, "আগামী তিন মাসের রক্ষণাবেক্ষণ")
        with past(self._ago(13)):
            purchase.approve(self.users[who.aen], org, waiting.pk)
        with past(self._ago(12)):
            purchase.approve(self.users[who.den], org, waiting.pk)  # approved: awaiting supply
        with past(self._ago(2)):
            raise_pr(rows[-2], 25, "মজুদ পুনঃআদেশ সীমার নিচে")  # with the AEN/SAEN

    def _recovery(self, cml: Office) -> None:
        who = cast()
        item, pool = self._held(cml, least=20)[3]
        rng = random.Random(f"{SEED}-recovery")  # noqa: S311
        with past(self._ago(6)), transaction.atomic():
            line = {"item": str(item.pk), "pool": pool, "grade": "NEW", "qty": "12"}
            out = self.hand_out(
                cml,
                self.users[who.user("sk", who.main)],
                [line],
                rng,
                expects_recovery=True,
                expected_recovery_qty="12",
            )
        with past(self._ago(4)), transaction.atomic():
            back = {"item": str(item.pk), "pool": "SAR", "grade": "US", "qty": "7", "rate": "1"}
            if not self.pools.get(item.pk) or "SAR" in self.pools[item.pk]:
                self.receive(cml, {"kind": "RECOVERED", "header": {"issue": str(out.pk)}, "lines": [back]})

    # ------------------------------------------------------------ what the dashboards read
    def snapshots(self, office: Office) -> None:
        yesterday = self.today - timedelta(days=1)
        day = self.starts[0]
        while day <= yesterday:
            month_end = day.day == calendar.monthrange(day.year, day.month)[1]
            snapshot_office(office, day, with_stock=month_end or day == yesterday)
            day += timedelta(days=1)


def fixed_default(name: str) -> tuple[int, int]:
    """What a store other than the three of the story issues in a month, and its reorder level."""
    _, monthly, level = FIXED[OUTSIDER][name]
    return monthly, level


def _again(work: Callable[[], object]) -> None:
    for attempt in range(6):
        try:
            work()
            return
        except OperationalError as error:
            if attempt == 5 or getattr(error.__cause__, "sqlstate", None) not in RETRY:
                raise


def stores(organization: Organization) -> list[Office]:
    """Every active store of the organogram. The proposed ones stay empty, for the opening-stock part of the demo, and so
    does an office somebody added by hand, such as the one of step 1."""
    levels = {level.code: level for level in OfficeLevel.objects.all()}
    keys = [spec.key for spec in org_services.parse_organogram(load_organogram_file(), levels)]
    if cast().stores:
        keys = [cast().store(code) for code in cast().stores]
    return list(
        Office.objects.filter(
            organization=organization, key__in=keys, warehouse__isnull=False, status=OfficeStatus.LIVE
        ).select_related("organization", "org_unit", "level", "parent").order_by("key")
    )  # fmt: skip


def already_told(organization: Organization) -> bool:
    return InventoryTransaction.objects.filter(organization=organization).exists()


def sanction(story: Story) -> None:
    """A demo sanction (the "approved stock" column of B.R.E/1730) for the story's items; BR's come with the Excel import."""
    for item in story.items:
        if item.name_bn in STORY_RATES:
            BrItemProfile.objects.filter(item=item, sanction_scale_default__isnull=True).update(
                sanction_scale_default=Decimal(FIXED[HELPER][item.name_bn][2] * 4)
            )


__all__ = ["Story", "already_told", "month_starts", "sanction", "stores"]
