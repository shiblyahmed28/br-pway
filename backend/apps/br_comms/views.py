"""br_comms: thin DRF views."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.common.api.pagination import PagePagination

from . import selectors
from .api_permissions import DemoOrNotifyLog
from .serializers import SmsOutboxSerializer


class SmsOutboxView(APIView):
    """The messages the mock SMS adapter took, newest first. `?to=` filters by number (part of it)."""

    permission_classes = [DemoOrNotifyLog]
    required_permission = {"get": "br.notify.log"}

    @extend_schema(responses=SmsOutboxSerializer(many=True))
    def get(self, request: Request) -> Response:
        queryset = selectors.sms_outbox()
        if request.query_params.get("to"):
            queryset = queryset.filter(to__contains=request.query_params["to"].strip().lstrip("+"))
        paginator = PagePagination()
        rows = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(SmsOutboxSerializer(rows, many=True).data)
