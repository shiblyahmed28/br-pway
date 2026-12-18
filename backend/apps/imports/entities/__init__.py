"""The kinds of data that can be imported (3.5, 4.2). `ENTITIES` maps `ImportEntity` values to their handlers."""

from .masterdata import ENTITIES as MASTERDATA
from .warehouses import ENTITIES as WAREHOUSES

ENTITIES = {**MASTERDATA, **WAREHOUSES}

__all__ = ["ENTITIES"]
