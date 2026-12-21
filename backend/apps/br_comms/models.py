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


class OtpPurpose(models.TextChoices):
    LOGIN = "LOGIN", "Sign-in"
    DIRECT_OUT = "DIRECT_OUT", "Direct stock out"
    REQ_COLLECT = "REQ_COLLECT", "Requisition collection"
    SET_PASSWORD = "SET_PASSWORD", "Set password"
    MOBILE_SIGNIN = "MOBILE_SIGNIN", "Mobile app sign-in"


class OtpChannel(models.TextChoices):
    EMAIL = "email", "E-mail"
    SMS = "sms", "SMS"
    BOTH = "email+sms", "E-mail and SMS"


class OtpChallenge(BaseModel):
    """One code that was sent. Only an HMAC of the code is stored, never the code. A challenge is used once."""

    purpose = models.CharField(max_length=20, choices=OtpPurpose.choices)
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    channel = models.CharField(max_length=10, choices=OtpChannel.choices)
    target_mask = models.CharField(max_length=120)  # `r***@x.com`, `01819-xxx456`: what the screen shows
    target_key = models.CharField(max_length=64)  # HMAC of the person or address, for rate limits
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)  # verified
    failed_at = models.DateTimeField(null=True, blank=True)  # attempts used up without the right code
    ref_type = models.CharField(max_length=40, blank=True)
    ref_id = models.CharField(max_length=64, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"]), models.Index(fields=["target_key", "-created_at"])]


class OtpSession(BaseModel):
    """A sign-in session (Keycloak `sid`) that has passed the login OTP. The gate lets its requests through."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    session_key = models.CharField(max_length=128)
    verified_at = models.DateTimeField()
    expires_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "session_key"], name="uniq_br_otp_session")]
        indexes = [models.Index(fields=["session_key"])]


class OtpLock(BaseModel):
    """A locked account: three failed challenges in a row. An administrator unlocks it (`unlocked_at` is set)."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    locked_at = models.DateTimeField()
    unlocked_at = models.DateTimeField(null=True, blank=True)
    unlocked_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        indexes = [models.Index(fields=["user", "unlocked_at"])]
