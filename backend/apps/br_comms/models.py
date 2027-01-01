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


class SmsDay(BaseModel):
    """How many SMS went out on one day (Asia/Dhaka), for the cost guard `br.sms.daily_limit` (14.5). A long message
    is charged by the gateway as several, so the parts are counted."""

    day = models.DateField(unique=True)
    parts = models.PositiveIntegerField(default=0)
    messages = models.PositiveIntegerField(default=0)
    warned_at = models.DateTimeField(null=True, blank=True)  # the Admin was told that the limit is near

    class Meta:
        ordering = ["-day"]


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
    TRANSFER_OUT = "TRANSFER_OUT", "Transfer dispatch"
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
    """Not used since step 12.2 (`br_login.LoginSession`). The rows of before are kept."""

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
        constraints = [
            models.UniqueConstraint(
                fields=["user"], condition=models.Q(unlocked_at__isnull=True), name="br_otplock_one_open_per_user"
            )
        ]


# ---------------------------------------------------------------- notifications (2.3)
class NotifyChannel(models.TextChoices):
    IN_APP = "IN_APP"
    EMAIL = "EMAIL"
    SMS = "SMS"
    PUSH = "PUSH"  # only for people with the app on a phone


class MatrixCell(BaseModel):
    """One switch of the notification matrix: event, recipient kind and channel. Missing cell = off."""

    event_code = models.CharField(max_length=80)
    recipient_kind = models.CharField(max_length=40)  # ACTOR, SUBJECT, REQUESTER, APPROVER, ADMIN, OFFICE_POST:SSAE ...
    channel = models.CharField(max_length=6, choices=NotifyChannel.choices)
    enabled = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event_code", "recipient_kind", "channel"], name="uniq_br_matrix_cell")
        ]
        ordering = ["event_code", "recipient_kind", "channel"]


class NotifyTemplate(BaseModel):
    """The Admin's own wording of one event, channel and language. Without a row the default file under
    `templates/notify/` is used."""

    event_code = models.CharField(max_length=80)
    channel = models.CharField(max_length=6, choices=NotifyChannel.choices)
    lang = models.CharField(max_length=2)  # bn | en
    subject = models.CharField(max_length=300, blank=True, default="")
    body = models.TextField()
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event_code", "channel", "lang"], name="uniq_br_notify_template")
        ]
        ordering = ["event_code", "channel", "lang"]


class DeliveryStatus(models.TextChoices):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"
    PENDING_DEVICE = "PENDING_DEVICE"  # rows of before 14.5 only
    SKIPPED = "SKIPPED"


class Delivery(BaseModel):
    """One message to one person (or address) on one channel: what was said and what became of it. IN_APP rows are
    also the person's inbox."""

    event_code = models.CharField(max_length=80)
    event_id = models.UUIDField()  # one per emit(); all deliveries of an event share it
    office = models.ForeignKey("br_org.Office", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    recipient = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )  # empty for the admin copy to a plain address
    recipient_kind = models.CharField(max_length=40)
    address = models.CharField(max_length=254, blank=True, default="")  # e-mail, +8801…, or the user id for in-app/push
    channel = models.CharField(max_length=6, choices=NotifyChannel.choices)
    lang = models.CharField(max_length=2, default="bn")
    subject = models.CharField(max_length=300, blank=True, default="")
    body = models.TextField()
    # IN_APP rows only: the same message in the other language, so the bell shows the language of the screen
    subject_alt = models.CharField(max_length=300, blank=True, default="")
    body_alt = models.TextField(blank=True, default="")
    link = models.CharField(max_length=300, blank=True, default="")
    status = models.CharField(max_length=14, choices=DeliveryStatus.choices, default=DeliveryStatus.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    error = models.CharField(max_length=300, blank=True, default="")  # reason code only, never the message body
    read_at = models.DateTimeField(null=True, blank=True)  # IN_APP
    ref_type = models.CharField(max_length=60, blank=True, default="")
    ref_id = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["event_id", "channel", "address"], name="uniq_br_delivery_per_event")
        ]
        indexes = [
            models.Index(fields=["recipient", "channel", "created_at"], name="br_delivery_inbox"),
            models.Index(fields=["event_code", "created_at"], name="br_delivery_event"),
            models.Index(fields=["status"], name="br_delivery_status"),
        ]


class PushDevice(BaseModel):
    """A phone that gets push messages (9.2, 14.5). A token belongs to the person who signed in on the phone last. It is
    deleted when Firebase reports that the app is gone."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    token = models.CharField(max_length=500, unique=True)
    platform = models.CharField(max_length=20, blank=True, default="")
    last_seen_at = models.DateTimeField()
