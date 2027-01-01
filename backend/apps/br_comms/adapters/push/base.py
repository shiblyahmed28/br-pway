"""The push adapter interface: one message to one phone."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class PushResult:
    status: str  # MOCKED, SENT or FAILED
    provider: str
    provider_id: str = ""
    error: str = ""
    retry: bool = True  # after FAILED: false when a second try cannot help
    dead: bool = False  # the provider says this token belongs to no installed app any more


class PushAdapter(ABC):
    name = ""

    def missing(self) -> list[str]:
        """The `.env` names that must be filled before this provider can send."""
        return []

    @abstractmethod
    def send(self, token: str, title: str, body: str, data: Mapping[str, str]) -> PushResult:
        """`title` and `body` show on a locked phone. `data` is only read by the app (where to go)."""
