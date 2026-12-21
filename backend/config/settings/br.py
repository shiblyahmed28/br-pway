"""BR edition settings. `base.py` ends with `from .br import *`, which adds the BR apps to INSTALLED_APPS."""

from .base import INSTALLED_APPS, env  # base.py has defined it by the time it imports this module

BR_APPS = [
    "apps.br_org",
    "apps.br_comms",
    "apps.br_items",
    "apps.br_store",
    "apps.br_transfer",
    "apps.br_purchase",
    "apps.br_reports",
    "apps.br_dash",
    "apps.br_map",
]

INSTALLED_APPS.extend(BR_APPS)  # type: ignore[has-type]  # base.py is only half-run here, on purpose

# Public BR UI configuration, served by GET /api/v1/br/config/ (apps.br_org). Infrastructure, so it lives in .env.
BR_DEMO_MODE = env.bool("BR_DEMO_MODE", default=False)
BR_DEFAULT_LANG = env("BR_DEFAULT_LANG", default="bn")
BR_LOGO_URL = "/br/br-logo.png"

# Who delivers the set-password link of a new login (apps.br_org.notifiers). 2.2 replaces the logging stand-in with
# the OTP service of br_comms.
BR_SET_PASSWORD_NOTIFIER = "apps.br_org.notifiers.LoggingSetPasswordNotifier"
