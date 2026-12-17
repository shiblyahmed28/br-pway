"""Celery app stub. FUTURE(0.5): tasks, beat schedule, SYSTEM actor wiring."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("smart_inventory")
app.config_from_object("django.conf:settings", namespace="CELERY")
# FUTURE(0.5): app.autodiscover_tasks()
