from django.apps import AppConfig


class IdentificationConfig(AppConfig):
    """Tables only: the label and scan code was removed (11.2). The app stays for its migrations."""

    name = "apps.identification"
    label = "identification"
    verbose_name = "Identification"
