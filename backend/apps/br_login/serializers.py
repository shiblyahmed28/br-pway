from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import Flow


class MobileField(serializers.CharField):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(max_length=30, **kwargs)


class SecretField(serializers.CharField):
    """A password as typed: spaces belong to it."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(max_length=200, trim_whitespace=False, write_only=True, **kwargs)


class LoginSerializer(serializers.Serializer[Any]):
    mobile = MobileField()
    password = SecretField()


class CodeRequestSerializer(serializers.Serializer[Any]):
    mobile = MobileField()
    flow = serializers.ChoiceField(choices=[Flow.FIRST_LOGIN, Flow.RESET, Flow.APP])


class ResendSerializer(serializers.Serializer[Any]):
    ticket = serializers.CharField(max_length=100)
    channel = serializers.ChoiceField(choices=["email"], required=False)


class ConfirmSerializer(serializers.Serializer[Any]):
    ticket = serializers.CharField(max_length=100)
    code = serializers.CharField(max_length=10)
    remember = serializers.BooleanField(required=False, default=False)
    device_id = serializers.CharField(max_length=200, required=False, default="", allow_blank=True)
    device_name = serializers.CharField(max_length=100, required=False, default="", allow_blank=True)


class NewPasswordSerializer(serializers.Serializer[Any]):
    ticket = serializers.CharField(max_length=100)
    new_password = SecretField()


class ChangePasswordSerializer(serializers.Serializer[Any]):
    current_password = SecretField()
    new_password = SecretField()


class RefreshSerializer(serializers.Serializer[Any]):
    refresh_token = serializers.CharField(max_length=200)
    device_id = serializers.CharField(max_length=200)


class NextSerializer(serializers.Serializer[Any]):
    """The answer of every login step."""

    next = serializers.ChoiceField(choices=["code", "password", "done"])
    ticket = serializers.CharField(required=False)
    masked_target = serializers.CharField(required=False)
    resend_after = serializers.IntegerField(required=False)
    sent = serializers.BooleanField(required=False)
    can_remember = serializers.BooleanField(required=False)
    access_token = serializers.CharField(required=False)
    refresh_token = serializers.CharField(required=False)
    expires_in = serializers.IntegerField(required=False)


class DeviceSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    kind = serializers.CharField()
    name = serializers.CharField()
    ip = serializers.CharField(allow_null=True)
    started_at = serializers.DateTimeField()
    last_seen_at = serializers.DateTimeField()
    current = serializers.BooleanField()
