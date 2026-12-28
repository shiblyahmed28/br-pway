"""Who plays the demo story, and how much of it is told.

`demo` is the story of docs/MANUALS.md: Cumilla, helped by Laksam, all stores, all items, three months. `e2e` is the
same story told small for the browser tests: Rajbari, helped by Kushtia, with Kashiani beside them. Jashore is a
neighbour in another sub-division with a little stock, so that the tests can prove what a person may not see.
The seed steps ask `cast()`; `seed_br_demo --profile` chooses it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Cast:
    name: str
    main: str  # office codes, as in SSAE/WAY-<code>
    helper: str  # a store of the same sub-division
    outsider: str  # a store of another sub-division under the same DEN
    aen: str  # user names of the officers in the story
    den: str
    stores: tuple[str, ...] = ()  # the stores with a history; empty: every active store
    months: int = 3  # full months of history before the current one
    items: int = 0  # how many items are seeded; 0: the whole list
    lines_a_month: int = 0  # issue lines a month of each store; 0: as the story says

    def store(self, code: str) -> str:
        return f"SSAE/WAY-{code}"

    @property
    def main_key(self) -> str:
        return self.store(self.main)

    @property
    def helper_key(self) -> str:
        return self.store(self.helper)

    @property
    def outsider_key(self) -> str:
        return self.store(self.outsider)

    def user(self, post: str, code: str) -> str:
        return f"{post}.{code.lower()}"

    @property
    def players(self) -> tuple[str, ...]:
        """The people the scenes between the offices need."""
        return (
            self.user("sk", self.main), self.user("ssae", self.main),
            self.user("sk", self.helper), self.user("ssae", self.helper),
            self.aen, self.den, MATE,
        )  # fmt: skip


MATE = "01730000228"
DEMO = Cast("demo", main="CML", helper="LKM", outsider="FNI", aen="aen.cml", den="den1.ctg")
E2E = Cast(
    "e2e", main="RB", helper="KST", outsider="JS", aen="aen.rb", den="den1.pey",
    stores=("RB", "KST", "KSNI", "JS"), months=2, items=30, lines_a_month=14,
)  # fmt: skip
PROFILES = {c.name: c for c in (DEMO, E2E)}

_active = DEMO


def cast() -> Cast:
    return _active


def use(profile: str) -> Cast:
    """Choose the cast for this process (and the ones it forks)."""
    global _active
    _active = PROFILES[profile]
    return _active
