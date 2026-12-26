"""Request and response shapes of the notification API."""

from __future__ import annotations

from rest_framework import serializers

from ..models import Delivery


class CellSerializer(serializers.Serializer[dict[str, object]]):
    event_code = serializers.CharField(max_length=80)
    recipient_kind = serializers.CharField(max_length=40)
    channel = serializers.CharField(max_length=6)
    enabled = serializers.BooleanField()


class MatrixUpdateSerializer(serializers.Serializer[dict[str, object]]):
    cells = CellSerializer(many=True, allow_empty=False)


class TemplateSaveSerializer(serializers.Serializer[dict[str, object]]):
    event_code = serializers.CharField(max_length=80)
    channel = serializers.CharField(max_length=6)
    lang = serializers.CharField(max_length=2)
    subject = serializers.CharField(max_length=300, allow_blank=True, default="")
    body = serializers.CharField(allow_blank=True, trim_whitespace=False)


class DeliverySerializer(serializers.ModelSerializer[Delivery]):
    office_key = serializers.CharField(source="office.key", read_only=True, default=None)
    recipient_name = serializers.SerializerMethodField()

    class Meta:
        model = Delivery
        fields = [
            "id", "event_code", "event_id", "office_key", "recipient_name", "recipient_kind", "address", "channel",
            "lang", "subject", "body", "status", "attempts", "next_attempt_at", "sent_at", "error", "ref_type",
            "ref_id", "created_at",
        ]  # fmt: skip
        read_only_fields = fields

    def get_recipient_name(self, obj: Delivery) -> str:
        user = obj.recipient
        return (user.display_name or user.username) if user else ""


class MineSerializer(serializers.ModelSerializer[Delivery]):
    class Meta:
        model = Delivery
        fields = ["id", "event_code", "channel", "status", "subject", "body", "sent_at", "created_at"]


class InboxSerializer(serializers.ModelSerializer[Delivery]):
    """`subject` and `body` are in the language of the screen (context `lang`); older rows without the other
    language keep the one they were written in."""

    office_key = serializers.CharField(source="office.key", read_only=True, default=None)
    subject = serializers.SerializerMethodField()
    body = serializers.SerializerMethodField()

    class Meta:
        model = Delivery
        fields = [
            "id",
            "event_code",
            "subject",
            "body",
            "link",
            "office_key",
            "read_at",
            "created_at",
            "ref_type",
            "ref_id",
        ]
        read_only_fields = fields

    def _pick(self, obj: Delivery, own: str, other: str) -> str:
        wanted = self.context.get("lang")
        if wanted and wanted != obj.lang and other:
            return other
        return own

    def get_subject(self, obj: Delivery) -> str:
        return self._pick(obj, obj.subject, obj.subject_alt)

    def get_body(self, obj: Delivery) -> str:
        return self._pick(obj, obj.body, obj.body_alt)
