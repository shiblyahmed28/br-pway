from rest_framework import serializers

from .models import OtpPurpose


class SendSerializer(serializers.Serializer[dict]):
    purpose = serializers.ChoiceField(choices=[OtpPurpose.LOGIN, OtpPurpose.DIRECT_OUT, OtpPurpose.REQ_COLLECT])
    ref_type = serializers.CharField(required=False, allow_blank=True, max_length=40)
    ref_id = serializers.CharField(required=False, allow_blank=True, max_length=64)


class VerifySerializer(serializers.Serializer[dict]):
    challenge_id = serializers.CharField(max_length=64)
    code = serializers.CharField(max_length=12)


class PreferenceSerializer(serializers.Serializer[dict]):
    channel = serializers.ChoiceField(choices=["email", "sms"])


class SetPasswordRequestSerializer(serializers.Serializer[dict]):
    identity = serializers.CharField(required=False, allow_blank=True, max_length=254)
    token = serializers.CharField(required=False, allow_blank=True, max_length=400)


class SetPasswordConfirmSerializer(serializers.Serializer[dict]):
    challenge_id = serializers.CharField(max_length=64)
    code = serializers.CharField(max_length=12)
    new_password = serializers.CharField(max_length=128, trim_whitespace=False)
