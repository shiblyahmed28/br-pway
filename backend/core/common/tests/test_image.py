"""The backend image holds its libraries compiled (BUG-226)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import django
import redis
import weasyprint


def test_the_libraries_of_the_image_are_compiled():
    """Else each server process compiles them again on its first requests, which took seconds on a busy machine."""
    for library in (django, redis, weasyprint):
        assert Path(importlib.util.cache_from_source(str(library.__file__))).exists(), library.__name__
