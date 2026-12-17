"""Serializer fields for quantities and money. JSON decimals are strings, never floats (AGENTS.md invariant 15)."""

from rest_framework import serializers


class QuantityField(serializers.DecimalField):
    """NUMERIC(18,6): rendered as a string with 6 decimals, e.g. "12.500000"."""

    def __init__(self, **kwargs: object) -> None:
        kwargs.setdefault("max_digits", 18)
        kwargs.setdefault("decimal_places", 6)
        super().__init__(**kwargs)  # type: ignore[arg-type]


class MoneyField(serializers.DecimalField):
    """NUMERIC(20,6): rendered as a string with 6 decimals."""

    def __init__(self, **kwargs: object) -> None:
        kwargs.setdefault("max_digits", 20)
        kwargs.setdefault("decimal_places", 6)
        super().__init__(**kwargs)  # type: ignore[arg-type]
