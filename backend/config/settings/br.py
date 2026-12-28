"""BR settings. `base.py` ends with `from .br import *`, which adds the BR apps to INSTALLED_APPS."""

import os

import environ
from celery.schedules import crontab

# base.py has defined all of these by the time it imports this module
from .base import CELERY_BEAT_SCHEDULE, INSTALLED_APPS, REST_FRAMEWORK

_env = environ.Env()  # base.py has put `.env` into the environment by now; `_` keeps it out of `import *`

BR_APPS = [
    "apps.br_org",
    "apps.br_comms",
    "apps.br_login",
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
BR_DEMO_MODE = _env.bool("BR_DEMO_MODE", default=False)
if os.environ.get("DJANGO_SETTINGS_MODULE", "").endswith(".test"):
    BR_DEMO_MODE = False  # tests must not depend on the developer's .env; a test that needs demo mode sets it itself
BR_SEED_WORKERS = _env.int("BR_SEED_WORKERS", default=0)  # stores the demo seed writes at once; 0: one per processor
BR_SEED_HISTORY = not os.environ.get("DJANGO_SETTINGS_MODULE", "").endswith(".test")  # its own test turns it on
BR_DEFAULT_LANG = _env("BR_DEFAULT_LANG", default="bn")
BR_LOGO_URL = "/br/br-logo.png"

# Who delivers the set-password link of a new login (apps.br_org.notifiers). 2.2 replaces the logging stand-in with
# the OTP service of br_comms.
BR_SET_PASSWORD_NOTIFIER = "apps.br_comms.notifier.OtpSetPasswordNotifier"

# E-mail and SMS (apps.br_comms, D-BR-006/007). EMAIL_MODE picks the SMTP server; the Gmail values are the
# EMAIL_HOST* settings of base.py. SMS_PROVIDER picks the SMS adapter; the real ones read these keys.
EMAIL_MODE = _env("EMAIL_MODE", default="mailpit")
BR_MAILPIT_HOST = _env("BR_MAILPIT_HOST", default="mailpit")
BR_MAILPIT_PORT = _env.int("BR_MAILPIT_PORT", default=1025)
SMS_PROVIDER = _env("SMS_PROVIDER", default="mock")
SMS_API_KEY = _env("SMS_API_KEY", default="")
SMS_API_SECRET = _env("SMS_API_SECRET", default="")  # CloudXino
SMS_USERNAME = _env("SMS_USERNAME", default="")
SMS_SENDER_ID = _env("SMS_SENDER_ID", default="")

CELERY_BEAT_SCHEDULE["br-send-queued-emails"] = {  # type: ignore[has-type]
    "task": "br_comms.send_queued_emails",
    "schedule": crontab(hour=0, minute=5),  # just after midnight Asia/Dhaka, when the cap resets
}

CELERY_BEAT_SCHEDULE["br-remind-recovery"] = {  # type: ignore[has-type]
    "task": "br_store.remind_recovery",
    "schedule": crontab(hour=8, minute=0),  # recovered material not yet back in the store
}

CELERY_BEAT_SCHEDULE["br-monthly-return-daily"] = {  # type: ignore[has-type]
    "task": "br_reports.monthly_return_daily",
    "schedule": crontab(minute=0),  # hourly; runs at `br.jobs.return_hour` (06:00)
}

CELERY_BEAT_SCHEDULE["br-scheduled-reports"] = {  # type: ignore[has-type]
    "task": "br_reports.dispatch_scheduled",
    "schedule": crontab(minute=0),  # hourly; runs at `br.jobs.report_hour` (07:00)
}

CELERY_BEAT_SCHEDULE["br-dash-snapshot"] = {  # type: ignore[has-type]
    "task": "br_dash.snapshot_nightly",
    "schedule": crontab(hour=1, minute=0),  # yesterday's state of every store, for the trend charts
}

CELERY_BEAT_SCHEDULE["br-recheck-reorder"] = {  # type: ignore[has-type]
    "task": "br_items.recheck_reorder",
    "schedule": crontab(hour=5, minute=30),  # a missed below-reorder crossing is repaired before the working day
}

CELERY_BEAT_SCHEDULE["br-purge-notification-bodies"] = {  # type: ignore[has-type]
    "task": "br_comms.purge_notification_bodies",
    "schedule": crontab(hour=3, minute=30),  # the text of old notifications; the log rows stay
}

CELERY_BEAT_SCHEDULE["br-requeue-notifications"] = {  # type: ignore[has-type]
    "task": "br_comms.requeue_notifications",
    "schedule": crontab(minute="*/5"),  # notifications left PENDING by a restart or a lost queue
}

# The OTP gate (apps.br_comms.authentication): the API asks every signed-in session for a one-time code when the setting
# `br.otp.login_enabled` is on. BR_OTP_GATE is the infrastructure switch behind it (tests turn it off unless they
# test it).
BR_OTP_GATE = _env.bool("BR_OTP_GATE", default=True)
if os.environ.get("DJANGO_SETTINGS_MODULE", "").endswith(".test"):
    BR_OTP_GATE = False
# One code that always works, for the demo and the browser tests. It counts only with DJANGO_DEBUG and BR_DEMO_MODE on
# (`apps.br_login.services`), and production refuses to start with it.
OTP_FIXED_CODE = _env("OTP_FIXED_CODE", default="")
CELERY_BEAT_SCHEDULE["br-login-purge"] = {  # type: ignore[has-type]
    "task": "br_login.purge",
    "schedule": crontab(hour=3, minute=45),  # old login tickets and counters
}
# Admin events (new office, new user, a locked account...) are also e-mailed here when it is set (notify, 2.3).
BR_ADMIN_COPY_EMAIL = _env("BR_ADMIN_COPY_EMAIL", default="")
# The address people open; used in e-mailed links.
BR_PUBLIC_URL = _env("BR_PUBLIC_URL", default="http://localhost:38080")

REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"] = [  # type: ignore[has-type]
    "apps.br_login.authentication.LoginAuthentication",
    "apps.br_comms.authentication.OtpGatedAuthentication",  # Keycloak, until 12.2
]
