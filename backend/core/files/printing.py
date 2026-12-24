"""Printed documents an edition adds (CR-108, UPSTREAM-006): a challan, a gate pass, a form in the edition's language.

An app registers `(kind, code)` with a function that checks the caller's access to the document and builds the file;
core serves it at `/api/v1/documents/<kind>/<id>/print/<code>/`. Core never opens the document itself, so the render
function must raise `NotFoundError` for a document the caller may not see (the same 404 as a missing one).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from core.accounts.models import User
from core.organizations.models import Organization


@dataclass(frozen=True)
class PrintedDocument:
    content: bytes
    content_type: str = "application/pdf"
    filename: str = "document.pdf"


Render = Callable[[User, Organization, str], PrintedDocument]

_templates: dict[tuple[str, str], Render] = {}


def register_print_template(kind: str, code: str, render: Render) -> None:
    """`kind` names the document (e.g. "issue"), `code` the form (e.g. "challan"). A second registration replaces."""
    _templates[(kind, code)] = render


def get(kind: str, code: str) -> Render | None:
    return _templates.get((kind, code))


def unregister(kind: str, code: str) -> None:
    _templates.pop((kind, code), None)


def render(user: User, organization: Organization, kind: str, pk: str | uuid.UUID, code: str) -> PrintedDocument | None:
    found = get(kind, code)
    return found(user, organization, str(pk)) if found else None
