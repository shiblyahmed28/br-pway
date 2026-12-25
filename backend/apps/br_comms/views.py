"""br_comms: thin DRF views."""

from __future__ import annotations

import uuid
from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.br_org import selectors as org_selectors
from core.audit.context import client_info
from core.audit.services import sessions
from core.common.api.pagination import PagePagination
from core.common.exceptions import ConflictError, NotFoundError, PermissionDeniedError, ValidationFailed
from core.organizations.context import current_organization
from core.rbac.api.permissions import ANY_MEMBER, RequiresPermission

from . import devices, otp, selectors, set_password
from .api_permissions import DemoOrNotifyLog
from .api_serializers import (
    PreferenceSerializer,
    SendSerializer,
    SetPasswordConfirmSerializer,
    SetPasswordRequestSerializer,
    VerifySerializer,
)
from .authentication import session_key
from .errors import OtpExpired, OtpInvalid, OtpLocked, answer, with_details
from .serializers import SmsOutboxSerializer


class SmsOutboxView(APIView):
    """The messages the mock SMS adapter took, newest first. `?to=` filters by number (part of it)."""

    permission_classes = [DemoOrNotifyLog]
    required_permission = {"get": "br.notify.log"}

    @extend_schema(responses=SmsOutboxSerializer(many=True))
    def get(self, request: Request) -> Response:
        organization = current_organization(request)
        if (
            not org_selectors.get_public_config()["demo_mode"]
            and not org_selectors.user_scope(
                request.user, organization, "br.notify.log"  # type: ignore[arg-type]
            ).everything
        ):
            raise PermissionDeniedError()  # every message is here: whole-organisation reach only
        queryset = selectors.sms_outbox(request.query_params.get("to", ""))
        paginator = PagePagination()
        rows = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(SmsOutboxSerializer(rows, many=True).data)


# ---------------------------------------------------------------- one-time codes (2.2)
def _client_ip(request: Request) -> str | None:
    return client_info(request).ip


def _failure(request: Request, result: otp.VerifyResult) -> Response:
    if result.reason == "locked":
        return answer(request, OtpLocked())
    if result.reason == "expired":
        return answer(request, OtpExpired())
    if result.attempts_left is not None:
        return answer(request, with_details(OtpInvalid(), attempts_left=result.attempts_left))
    return answer(request, OtpInvalid())


class OtpSendView(APIView):
    """Ask for a code for the signed-in person. Exempt from the OTP gate (it is how the gate is opened)."""

    permission_classes = [RequiresPermission]
    required_permission = {"post": ANY_MEMBER}

    @extend_schema(request=SendSerializer, responses=dict)
    def post(self, request: Request) -> Response:
        data = SendSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        ref = (body["ref_type"], body.get("ref_id", "")) if body.get("ref_type") else None
        if body["purpose"] == "LOGIN":  # a sign-in code belongs to the sign-in that asked for it
            sid = sessions.session_id_of(request.auth) if isinstance(request.auth, dict) else ""
            if sid:
                ref = (otp.SESSION_REF, sid[:64])
        sent = otp.OtpService().send(body["purpose"], user=cast(Any, request.user), ref=ref, ip=_client_ip(request))
        return Response(
            {
                "challenge_id": sent.challenge_id,
                "channel": sent.channel,
                "masked_target": sent.masked_target,
                "resend_after": sent.resend_after,
            }
        )


class OtpVerifyView(APIView):
    permission_classes = [RequiresPermission]
    required_permission = {"post": ANY_MEMBER}

    @extend_schema(request=VerifySerializer, responses=dict)
    def post(self, request: Request) -> Response:
        data = VerifySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        claims = request.auth if isinstance(request.auth, dict) else {}
        result = otp.OtpService().verify(
            data.validated_data["challenge_id"],
            data.validated_data["code"],
            user=cast(Any, request.user),
            session_key=session_key(claims) if claims else None,
        )
        if not result.ok:
            return _failure(request, result)
        return Response({"verified": True, "purpose": result.purpose})


class OtpEndSessionView(APIView):
    """Called by the shell just before it signs out of Keycloak: the verified session of this sign-in ends."""

    permission_classes = [RequiresPermission]
    required_permission = {"post": ANY_MEMBER}

    @extend_schema(request=None, responses=dict)
    def post(self, request: Request) -> Response:
        claims = request.auth if isinstance(request.auth, dict) else {}
        ended = otp.end_session(cast(Any, request.user), session_key(claims)) if claims else 0
        return Response({"ended": ended})


class OtpPreferenceView(APIView):
    """The person's own channel choice, used when the setting `br.otp.channel` is `user_choice`."""

    permission_classes = [RequiresPermission]
    required_permission = {"get": ANY_MEMBER, "patch": ANY_MEMBER}

    def _body(self, request: Request) -> dict[str, Any]:
        user = cast(Any, request.user)
        mode = otp.channel_mode()
        contacts = otp.contacts_of(user)
        return {
            "mode": mode,
            "can_choose": mode == "user_choice" and otp.can_choose_channel(user),
            "channel": otp.preferred_channel(user),
            "has_email": bool(contacts.email),
            "has_mobile": bool(contacts.mobile),
        }

    @extend_schema(responses=dict)
    def get(self, request: Request) -> Response:
        return Response(self._body(request))

    @extend_schema(request=PreferenceSerializer, responses=dict)
    def patch(self, request: Request) -> Response:
        data = PreferenceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        otp.set_preference(cast(Any, request.user), data.validated_data["channel"])
        return Response(self._body(request))


class PublicFlowView(APIView):
    """A page people reach before they can sign in: no token, no permission. The route is listed in `PUBLIC` of
    `tests/authz/edition_matrix.py` (core's authorization matrix accepts it, UPSTREAM-002); the one-time code and the
    rate limits are the guard."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]


class SetPasswordRequestView(PublicFlowView):
    """Public. Asks for the code that lets a person choose a password; the answer never says whether they exist."""

    @extend_schema(request=SetPasswordRequestSerializer, responses=dict)
    def post(self, request: Request) -> Response:
        data = SetPasswordRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        if not (body.get("identity") or body.get("token")):
            raise ValidationFailed(
                "Enter your e-mail address or mobile number.", message_bn="ইমেইল ঠিকানা বা মোবাইল নম্বর দিন।",
                details=[{"field": "identity", "code": "required", "message": "Required."}],
            )  # fmt: skip
        return Response(
            set_password.request_code(
                identity=body.get("identity", ""), token=body.get("token", ""), ip=_client_ip(request)
            )
        )


class SetPasswordConfirmView(PublicFlowView):
    @extend_schema(request=SetPasswordConfirmSerializer, responses=dict)
    def post(self, request: Request) -> Response:
        data = SetPasswordConfirmSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        result = set_password.confirm(body["challenge_id"], body["code"], body["new_password"])
        if not result.ok:
            return _failure(request, result)
        return Response({"ok": True, "username": set_password.username_of(result)})


class PushDeviceSerializer(serializers.Serializer[Any]):
    token = serializers.CharField(max_length=500)
    platform = serializers.CharField(max_length=20, required=False, allow_blank=True)


class PushDeviceView(APIView):
    """The signed-in person's phone: POST remembers it for push messages, DELETE forgets it (on sign-out)."""

    permission_classes = [RequiresPermission]
    required_permission = {"post": ANY_MEMBER, "delete": ANY_MEMBER}

    def _data(self, request: Request) -> dict[str, Any]:
        data = PushDeviceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return dict(data.validated_data)

    @extend_schema(request=PushDeviceSerializer, responses=dict)
    def post(self, request: Request) -> Response:
        data = self._data(request)
        devices.register(cast(Any, request.user), data["token"], data.get("platform", ""))
        return Response({"ok": True}, status=201)

    @extend_schema(request=PushDeviceSerializer, responses={204: None})
    def delete(self, request: Request) -> Response:
        devices.forget(cast(Any, request.user), self._data(request)["token"])
        return Response(status=204)


class OtpUnlockView(APIView):
    """An administrator opens an account that was locked by failed codes. The person is an employee in their reach."""

    permission_classes = [RequiresPermission]
    required_permission = {"post": "br.hrm.manage"}

    @extend_schema(request=None, responses=dict)
    def post(self, request: Request, pk: uuid.UUID) -> Response:
        actor = cast(Any, request.user)
        employee = org_selectors.employees_qs(actor, current_organization(request)).filter(pk=pk).first()
        if employee is None:
            raise NotFoundError()
        if employee.user_id is None:
            raise ConflictError("The employee has no login.", message_bn="কর্মীর লগইন নেই।", code="no_login")
        return Response({"unlocked": otp.unlock(cast(Any, employee.user), actor=actor)})
