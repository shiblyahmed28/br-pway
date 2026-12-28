"""br_login: thin DRF views. The steps before the login is complete are public; the codes and limits guard them."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any, cast

from django.conf import settings
from django.middleware.csrf import get_token, rotate_token
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.audit.context import client_info
from core.common.exceptions import NotFoundError
from core.rbac.api.permissions import ANY_MEMBER, RequiresPermission

from . import selectors, services
from . import services_session as sessions
from .authentication import BROWSER_COOKIE, COOKIE, admit, session_of
from .models import SessionEnd
from .serializers import (
    ChangePasswordSerializer,
    CodeRequestSerializer,
    ConfirmSerializer,
    DeviceSerializer,
    LoginSerializer,
    NewPasswordSerializer,
    NextSerializer,
    RefreshSerializer,
    ResendSerializer,
)


def _data(serializer: type[Any], request: Request) -> dict[str, Any]:
    data = serializer(data=request.data)
    data.is_valid(raise_exception=True)
    return dict(data.validated_data)


def _cookie(response: Response, name: str, value: str, max_age: timedelta | None = None) -> None:
    response.set_cookie(
        name, value, max_age=max_age, httponly=True, secure=settings.SESSION_COOKIE_SECURE, samesite="Lax", path="/"
    )


def _tokens(tokens: sessions.AppTokens) -> dict[str, Any]:
    return {
        "access_token": tokens.access,
        "refresh_token": tokens.refresh,
        "expires_in": sessions.ACCESS_MINUTES * 60,
    }


def _answer(request: Request, result: services.Next) -> Response:
    body: dict[str, Any] = {"next": result.step}
    if result.ticket:
        body["ticket"] = result.ticket
    if result.step == "code":
        body |= {"masked_target": result.masked_target, "resend_after": result.resend_after, "sent": result.sent}
    if result.can_remember:
        body["can_remember"] = True
    if result.tokens:
        body |= _tokens(result.tokens)
    response = Response(body)
    response["Cache-Control"] = "no-store"
    if result.session is not None:
        admit(result.session, request)  # core's list of sessions knows it from the first moment
    if result.cookie:
        rotate_token(request._request)
        get_token(request._request)
        _cookie(response, COOKIE, result.cookie)
    if result.browser:
        _cookie(response, BROWSER_COOKIE, result.browser, timedelta(days=365))  # the setting decides how long it counts
    return response


class PublicStep(APIView):
    """No token, no permission: listed in `PUBLIC` of `tests/authz/br_matrix.py`. JSON only, so another website
    cannot send these requests from a visitor's browser."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]


class LoginView(PublicStep):
    """Website: mobile number and password. The code is sent only when both are right."""

    @extend_schema(request=LoginSerializer, responses=NextSerializer)
    def post(self, request: Request) -> Response:
        data = _data(LoginSerializer, request)
        browser = request.COOKIES.get(BROWSER_COOKIE, "")
        return _answer(request, services.login(data["mobile"], data["password"], client_info(request), browser=browser))


class CodeRequestView(PublicStep):
    """First login, forgotten password and phone app: ask for a code. The answer is the same for every number."""

    @extend_schema(request=CodeRequestSerializer, responses=NextSerializer)
    def post(self, request: Request) -> Response:
        data = _data(CodeRequestSerializer, request)
        return _answer(request, services.start(data["flow"], data["mobile"], client_info(request)))


class CodeResendView(PublicStep):
    @extend_schema(request=ResendSerializer, responses=NextSerializer)
    def post(self, request: Request) -> Response:
        data = _data(ResendSerializer, request)
        return _answer(request, services.resend(data["ticket"], client_info(request), channel=data.get("channel", "")))


class CodeConfirmView(PublicStep):
    @extend_schema(request=ConfirmSerializer, responses=NextSerializer)
    def post(self, request: Request) -> Response:
        data = _data(ConfirmSerializer, request)
        return _answer(
            request,
            services.confirm(
                data["ticket"], data["code"], client_info(request), remember=data["remember"],
                device_id=data["device_id"], device_name=data["device_name"],
            ),
        )  # fmt: skip


class NewPasswordView(PublicStep):
    """The last step of the first login and of a forgotten password; the person is signed in afterwards."""

    @extend_schema(request=NewPasswordSerializer, responses=NextSerializer)
    def post(self, request: Request) -> Response:
        data = _data(NewPasswordSerializer, request)
        return _answer(request, services.set_password(data["ticket"], data["new_password"], client_info(request)))


class RefreshView(PublicStep):
    """Phone app: new tokens for an old refresh token, which works once."""

    @extend_schema(request=RefreshSerializer, responses=NextSerializer)
    def post(self, request: Request) -> Response:
        data = _data(RefreshSerializer, request)
        response = Response({"next": "done", **_tokens(sessions.renew(data["refresh_token"], data["device_id"]))})
        response["Cache-Control"] = "no-store"
        return response


class SignedInView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER, "post": ANY_MEMBER, "delete": ANY_MEMBER}


class ChangePasswordView(SignedInView):
    @extend_schema(request=ChangePasswordSerializer, responses={204: None})
    def post(self, request: Request) -> Response:
        data = _data(ChangePasswordSerializer, request)
        services.change_password(
            cast(Any, request.user), data["current_password"], data["new_password"], client_info(request),
            keep=session_of(request),
        )  # fmt: skip
        return Response(status=204)


class LogoutView(SignedInView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request: Request) -> Response:
        session = session_of(request)
        if session is not None:
            services.logout(session, client_info(request))
        response = Response(status=204)
        response.delete_cookie(COOKIE, path="/", samesite="Lax")
        return response


class DevicesView(SignedInView):
    """The browsers and phones the person is signed in with."""

    @extend_schema(responses=DeviceSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = selectors.devices(cast(Any, request.user), session_of(request))
        return Response(DeviceSerializer(rows, many=True).data)


class DeviceView(SignedInView):
    @extend_schema(responses={204: None})
    def delete(self, request: Request, pk: uuid.UUID) -> Response:
        user = cast(Any, request.user)
        session = selectors.open_sessions(user).filter(pk=pk).first()
        if session is None:
            raise NotFoundError()
        sessions.end(session, SessionEnd.DEVICE_ENDED, actor=user)
        return Response(status=204)
