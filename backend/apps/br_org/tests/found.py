"""For lookups a test knows must succeed: fails with a clear message instead of "None has no attribute"."""

from __future__ import annotations


def found[T](value: T | None) -> T:
    assert value is not None, "the test expected a row here"
    return value
