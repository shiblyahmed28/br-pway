"""The demo adapter: nothing leaves the server. The delivery log shows what the phone would have shown."""

from __future__ import annotations

from collections.abc import Mapping

from .base import PushAdapter, PushResult


class MockPushAdapter(PushAdapter):
    name = "mock"

    def send(self, token: str, title: str, body: str, data: Mapping[str, str]) -> PushResult:
        return PushResult("MOCKED", self.name)
