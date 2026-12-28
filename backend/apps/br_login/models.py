"""br_login: our own login (docs/modules/login.md). Passwords, codes and tokens are stored as hashes only."""

from django.db import models

from core.common.models import BaseModel


class LoginAccount(BaseModel):
    """What a person signs in with. The number is the one of the staff record; `mobile` is used only for a person
    without a staff record (the first Admin). No row or no hash: the person has not done the first login yet."""

    user = models.OneToOneField("accounts.User", on_delete=models.CASCADE, related_name="+")
    mobile = models.CharField(max_length=14, null=True, blank=True, unique=True)  # +8801XXXXXXXXX
    password_hash = models.CharField(max_length=200, blank=True, default="")  # Argon2
    password_set_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"login of {self.user_id}"


class LoginGuard(BaseModel):
    """Wrong passwords and codes of one mobile number, whether or not the number exists: the answers stay the same."""

    key = models.CharField(max_length=64, unique=True)  # HMAC of the number
    failures = models.PositiveSmallIntegerField(default=0)
    last_try_at = models.DateTimeField(null=True, blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"login guard {self.pk}"


class Flow(models.TextChoices):
    LOGIN = "LOGIN", "Website login"
    FIRST_LOGIN = "FIRST_LOGIN", "First login on the website"
    RESET = "RESET", "Forgotten password"
    APP = "APP", "Phone app login"


class Step(models.TextChoices):
    CODE = "CODE", "The code is asked for"
    PASSWORD = "PASSWORD", "The code was right, a password is asked for"


class LoginTicket(BaseModel):
    """Remembers a half-finished login for 10 minutes. It opens nothing. `user` is empty for an unknown number: such a
    ticket behaves the same, and no code is ever right. The code lives here, so it is good for this login only."""

    token_hash = models.CharField(max_length=64, unique=True)
    flow = models.CharField(max_length=12, choices=Flow.choices)
    step = models.CharField(max_length=8, choices=Step.choices, default=Step.CODE)
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    number_key = models.CharField(max_length=64)
    code_hash = models.CharField(max_length=64, blank=True, default="")
    code_expires_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["expires_at"])]

    def __str__(self) -> str:
        return f"{self.flow} ticket {self.pk}"


class Kind(models.TextChoices):
    WEB = "WEB", "Website"
    APP = "APP", "Phone app"


class SessionEnd(models.TextChoices):
    LOGOUT = "LOGOUT", "Signed out"
    IDLE = "IDLE", "Not used"
    EXPIRED = "EXPIRED", "Too old"
    DEVICE_ENDED = "DEVICE_ENDED", "Ended from the list of devices"
    PASSWORD = "PASSWORD", "The password was changed"
    STOLEN = "STOLEN", "An old refresh token or another phone was used"


class LoginSession(BaseModel):
    """One signed-in browser or phone. The browser holds a cookie, the phone a short access token; both are found by
    hash, so ending the row ends the access at once."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=3, choices=Kind.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    token_expires_at = models.DateTimeField(null=True, blank=True)  # the access token of a phone
    device_hash = models.CharField(max_length=64, blank=True, default="")
    device_name = models.CharField(max_length=100, blank=True, default="")
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True, default="")
    started_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    end_reason = models.CharField(max_length=12, choices=SessionEnd.choices, blank=True, default="")

    class Meta:
        ordering = ["-last_seen_at"]
        indexes = [models.Index(fields=["user", "ended_at"])]

    def __str__(self) -> str:
        return f"{self.kind} session {self.pk}"


class RefreshToken(BaseModel):
    """Each refresh token works once. Used ones are kept: seeing one again means it was copied."""

    session = models.ForeignKey(LoginSession, on_delete=models.CASCADE, related_name="refresh_tokens")
    token_hash = models.CharField(max_length=64, unique=True)
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"refresh token of {self.session_id}"


class RememberedBrowser(BaseModel):
    """A browser in which the person ticked "Remember this computer"."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    remembered_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "ended_at"])]

    def __str__(self) -> str:
        return f"browser of {self.user_id}"
