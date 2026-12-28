from __future__ import annotations

from django.apps import AppConfig


class BrLoginConfig(AppConfig):
    name = "apps.br_login"
    label = "br_login"
    verbose_name = "BR: Login"

    def ready(self) -> None:
        from . import schema  # noqa: F401  (registers the API schema extension)
