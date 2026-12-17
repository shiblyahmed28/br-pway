"""Local user records linked to Keycloak identities. Keycloak owns passwords: there is no password field here."""

from django.db import models

from core.common.models import BaseModel


class User(BaseModel):
    """One row per Keycloak `sub`, created just-in-time on the first valid request (docs/modules/accounts.md).

    Not a Django auth user: `django.contrib.auth` is not installed (D-028). Authorization (roles, scope) lives in
    `core.rbac` (1.3), never in Keycloak. FUTURE(1.2): profile, employee link, preferences, Keycloak admin adapter.
    """

    keycloak_sub = models.CharField(max_length=64, unique=True)
    username = models.CharField(max_length=150, unique=True)
    email = models.EmailField(blank=True, default="")
    display_name = models.CharField(max_length=200, blank=True, default="")
    is_active = models.BooleanField(default=True)  # deactivated users are refused with 401; never deleted
    is_super_admin = models.BooleanField(
        default=False
    )  # bootstrapped by `create_super_admin` (1.2), never from a token
    last_login_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["username"]

    def __str__(self) -> str:
        return self.username

    # The attributes DRF and Django expect from a request user.
    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False
