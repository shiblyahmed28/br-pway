"""Photos and papers on map records go through core's attachments: one owner type per kind (br_map.station, ...).
Positions and track are open to every member who may open the map (UPSTREAM-009: `public_to_viewers`), and
adding a file follows `br.map.edit`.
"""

from __future__ import annotations

import uuid

from core.files import owners
from core.organizations.models import Organization

from .models import Place, RailLine, Station, TrackSegment

MODELS = {"station": Station, "segment": TrackSegment, "line": RailLine, "place": Place}


def _resolver(model):  # type: ignore[no-untyped-def]
    def resolve(org: Organization, pk: uuid.UUID) -> owners.OwnerRecord | None:
        obj = model.objects.filter(organization=org, pk=pk).first()
        return owners.OwnerRecord(obj, None, public_to_viewers=True) if obj else None

    return resolve


def register_all() -> None:
    for kind, model in MODELS.items():
        owners.register(
            f"br_map.{kind}", _resolver(model), view_permission="br.map.view", manage_permission="br.map.edit"
        )
