"""BR edition settings. `base.py` ends with `from .br import *`, which adds the BR apps to INSTALLED_APPS."""

import os

from celery.schedules import crontab

from .base import CELERY_BEAT_SCHEDULE, INSTALLED_APPS, env  # base.py has defined it by the time it imports this module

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
if os.environ.get("DJANGO_SETTINGS_MODULE", "").endswith(".test"):
    BR_DEMO_MODE = False  # tests must not depend on the developer's .env; a test that needs demo mode sets it itself
BR_DEFAULT_LANG = env("BR_DEFAULT_LANG", default="bn")
BR_LOGO_URL = "/br/br-logo.png"

# Who delivers the set-password link of a new login (apps.br_org.notifiers). 2.2 replaces the logging stand-in with
# the OTP service of br_comms.
BR_SET_PASSWORD_NOTIFIER = "apps.br_org.notifiers.LoggingSetPasswordNotifier"

# E-mail and SMS (apps.br_comms, D-BR-006/007). EMAIL_MODE picks the SMTP server; the Gmail values are the
# EMAIL_HOST* settings of base.py. SMS_PROVIDER picks the SMS adapter; the real ones read these keys.
EMAIL_MODE = env("EMAIL_MODE", default="mailpit")
BR_MAILPIT_HOST = env("BR_MAILPIT_HOST", default="mailpit")
BR_MAILPIT_PORT = env.int("BR_MAILPIT_PORT", default=1025)
SMS_PROVIDER = env("SMS_PROVIDER", default="mock")
SMS_API_KEY = env("SMS_API_KEY", default="")
SMS_USERNAME = env("SMS_USERNAME", default="")
SMS_SENDER_ID = env("SMS_SENDER_ID", default="")

CELERY_BEAT_SCHEDULE["br-send-queued-emails"] = {  # type: ignore[has-type]
    "task": "br_comms.send_queued_emails",
    "schedule": crontab(hour=0, minute=5),  # just after midnight Asia/Dhaka, when the cap resets
}
