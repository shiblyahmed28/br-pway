"""br_org: read-only queries. Office scope comes from br_org.selectors once it exists (1.3)."""

from typing import Any, TypedDict

from django.conf import settings


class BrConfig(TypedDict):
    demo_mode: bool
    default_lang: str
    logo_url: str


def get_public_config() -> BrConfig:
    """Non-sensitive UI configuration the shell needs before and after sign-in. Nothing office-bound lives here."""
    lang: Any = getattr(settings, "BR_DEFAULT_LANG", "bn")
    return {
        "demo_mode": bool(getattr(settings, "BR_DEMO_MODE", False)),
        "default_lang": lang if lang in ("bn", "en") else "bn",
        "logo_url": str(getattr(settings, "BR_LOGO_URL", "/br/br-logo.png")),
    }
