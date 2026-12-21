"""br_org: thin DRF views."""

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import selectors
from .serializers import BrConfigSerializer


class BrConfigView(APIView):
    """Any signed-in user. Core requires every /api/v1 route to be authenticated. Holds no office data."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=BrConfigSerializer)
    def get(self, request: Request) -> Response:
        return Response(BrConfigSerializer(selectors.get_public_config()).data)
