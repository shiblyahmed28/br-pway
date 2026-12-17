from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.common.api.permissions import IsAuthenticatedUser

from .. import selectors
from .serializers import MeSerializer


class MeView(APIView):
    """The signed-in user. Needs authentication only; it exposes nothing but the caller's own record."""

    permission_classes = [IsAuthenticatedUser]
    pagination_class = None

    @extend_schema(responses=MeSerializer, operation_id="me_retrieve")
    def get(self, request: Request) -> Response:
        return Response(MeSerializer(selectors.me_payload(request.user)).data)  # type: ignore[arg-type]
