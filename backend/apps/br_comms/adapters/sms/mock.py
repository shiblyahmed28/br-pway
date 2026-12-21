"""The demo adapter: nothing leaves the server; the message is written to the outbox page."""

from __future__ import annotations

from ...models import SmsOutbox, SmsStatus
from .base import SmsAdapter, SmsResult, count_segments


class MockSmsAdapter(SmsAdapter):
    name = "mock"

    def send(self, to: str, text: str, sender: str) -> SmsResult:
        seg = count_segments(text)
        row = SmsOutbox.objects.create(
            to=to, sender=sender, text=text, encoding=seg.encoding, parts=seg.parts,
            status=SmsStatus.MOCKED, provider=self.name,
        )  # fmt: skip
        return SmsResult(status=SmsStatus.MOCKED, provider=self.name, provider_id=str(row.pk), parts=seg.parts)
