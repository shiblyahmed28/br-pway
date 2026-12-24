"""Reads of the notification tables. Office scope is applied here, once (D-BR-017)."""

from __future__ import annotations

from datetime import date
from typing import Any

from django.conf import settings
from django.db.models import Q, QuerySet

from apps.br_org import selectors as org_selectors
from core.accounts.models import User
from core.organizations.models import Organization

from ..models import Delivery, MatrixCell, NotifyChannel, NotifyTemplate
from . import catalogue, render


def visible_deliveries(user: User, organization: Organization, permission: str) -> QuerySet[Delivery]:
    """The log rows of offices the person reaches. Rows with no office (system events, admin copies) are for people who
    reach the whole organisation only."""
    scope = org_selectors.user_scope(user, organization, permission)
    if scope.everything:
        return Delivery.objects.all()
    offices = org_selectors.offices_in_scope(organization, scope).values("pk")
    return Delivery.objects.filter(office__in=offices)


def filter_deliveries(queryset: QuerySet[Delivery], params: Any) -> QuerySet[Delivery]:
    for field, lookup in (("event", "event_code"), ("channel", "channel"), ("status", "status")):
        if params.get(field):
            queryset = queryset.filter(**{lookup: params[field]})
    if params.get("office"):
        queryset = queryset.filter(office__key=params["office"])
    if params.get("from"):
        queryset = queryset.filter(created_at__date__gte=date.fromisoformat(params["from"]))
    if params.get("to"):
        queryset = queryset.filter(created_at__date__lte=date.fromisoformat(params["to"]))
    if params.get("q"):
        text = params["q"].strip()
        queryset = queryset.filter(
            Q(address__icontains=text) | Q(recipient__username__icontains=text) | Q(ref_id__icontains=text)
        )
    return queryset.select_related("office", "recipient")


def inbox(user: User) -> QuerySet[Delivery]:
    return Delivery.objects.filter(recipient=user, channel=NotifyChannel.IN_APP).select_related("office")


def mine(user: User) -> QuerySet[Delivery]:
    """Everything sent to this person on any channel (their own rows only), newest first (D-BR-061)."""
    return Delivery.objects.filter(recipient=user)


def unread_count(user: User) -> int:
    return inbox(user).filter(read_at__isnull=True).count()


CH = catalogue.CHANNELS


def matrix() -> dict[str, Any]:
    """Every event with its recipient rows and the state of each (event, kind, channel); a missing cell is off."""
    state = {(c.event_code, c.recipient_kind, c.channel): c.enabled for c in MatrixCell.objects.all()}
    events = []
    for event in catalogue.all_events():
        kinds = list(event.recipient_kinds)
        for code, kind, _channel in state:  # post rows the Admin added
            if code == event.code and kind not in kinds:
                kinds.append(kind)
        events.append(
            {
                "code": event.code, "module": event.module, "name_bn": event.name_bn, "name_en": event.name_en,
                "admin_copy": event.admin_copy,
                "rows": [
                    {"recipient_kind": kind, "channels": {ch: state.get((event.code, kind, ch), False) for ch in CH}}
                    for kind in kinds
                ],
            }
        )  # fmt: skip
    return {
        "channels": list(catalogue.CHANNELS),
        "sms_provider": str(getattr(settings, "SMS_PROVIDER", "mock")),
        "events": events,
    }


def templates() -> list[dict[str, Any]]:
    """Every event, channel and language with its wording: the Admin's row, else the default file."""
    custom = {(t.event_code, t.channel, t.lang): t for t in NotifyTemplate.objects.all()}
    rows = []
    for event in catalogue.all_events():
        for channel in ("IN_APP", "EMAIL", "SMS"):
            for lang in catalogue.LANGS:
                row = custom.get((event.code, channel, lang))
                text = render.default_wording(event.code, channel, lang)
                shown = (
                    (row.subject, row.body, row.version) if row else ((text.subject, text.body, 0) if text else None)
                )
                rows.append(
                    {
                        "event_code": event.code, "channel": channel, "lang": lang,
                        "subject": shown[0] if shown else "", "body": shown[1] if shown else "",
                        "source": "custom" if row else ("default" if text else "missing"),
                        "version": shown[2] if shown else 0,
                        "variables": [*catalogue.COMMON_VARIABLES, *event.variables],
                    }
                )  # fmt: skip
    return rows
