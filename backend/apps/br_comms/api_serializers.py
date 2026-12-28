from rest_framework import serializers

from .models import OtpPurpose


class SendSerializer(serializers.Serializer[dict]):
    purpose = serializers.ChoiceField(choices=[OtpPurpose.DIRECT_OUT, OtpPurpose.REQ_COLLECT])
    ref_type = serializers.CharField(required=False, allow_blank=True, max_length=40)
    ref_id = serializers.CharField(required=False, allow_blank=True, max_length=64)


class VerifySerializer(serializers.Serializer[dict]):
    challenge_id = serializers.CharField(max_length=64)
    code = serializers.CharField(max_length=12)


class PreferenceSerializer(serializers.Serializer[dict]):
    channel = serializers.ChoiceField(choices=["email", "sms"])
