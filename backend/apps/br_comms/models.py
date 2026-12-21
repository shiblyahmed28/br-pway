"""br_comms: models (docs/DATABASE.md). Bodies are kept only here (outbox tables), never in logs."""

from django.db import models

from core.common.models import BaseModel


class SmsStatus(models.TextChoices):
    MOCKED = "MOCKED", "Mocked (not sent)"
    SENT = "SENT", "Sent"
    FAILED = "FAILED", "Failed"


class SmsOutbox(BaseModel):
    """One SMS the mock adapter took. It stands in for the gateway until a real provider is configured."""

    to = models.CharField(max_length=20)
    sender = models.CharField(max_length=11)
    text = models.TextField()
    encoding = models.CharField(max_length=5)  # GSM7 or UCS2
    parts = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=10, choices=SmsStatus.choices, default=SmsStatus.MOCKED)
    provider = models.CharField(max_length=20, default="mock")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["-created_at"]), models.Index(fields=["to"])]

    def __str__(self) -> str:
        return f"{self.to} {self.status}"


class EmailStatus(models.TextChoices):
    SENT = "SENT", "Sent"
    QUEUED = "QUEUED", "Queued for a later day (daily cap)"
    FAILED = "FAILED", "Failed"


class EmailOutbox(BaseModel):
    """Every e-mail BR sent, queued or failed. The daily cap guard counts the SENT rows of today. A queued row keeps
    the message (text, html, attachments) until it is sent, then clears them."""

    to = models.CharField(max_length=254)
    subject = models.CharField(max_length=300)
    text = models.TextField(blank=True)
    html = models.TextField(blank=True)
    attachments = models.JSONField(default=list, blank=True)  # [[name, content type, base64]] while queued
    status = models.CharField(max_length=10, choices=EmailStatus.choices)
    mode = models.CharField(max_length=10, blank=True)  # mailpit or gmail
    send_on = models.DateField(null=True, blank=True)  # the first day a queued mail may go
    sent_at = models.DateTimeField(null=True, blank=True)
    message_id = models.CharField(max_length=200, blank=True)
    error = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "sent_at"]), models.Index(fields=["status", "send_on"])]

    def __str__(self) -> str:
        return f"{self.to} {self.status}"
