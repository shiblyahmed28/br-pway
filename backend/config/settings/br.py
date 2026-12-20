"""BR edition settings. `base.py` ends with `from .br import *`, which adds the BR apps to INSTALLED_APPS."""

from .base import INSTALLED_APPS  # base.py has defined it by the time it imports this module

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
