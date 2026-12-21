"""br_comms: DRF serializers."""

from rest_framework import serializers

from .models import SmsOutbox


class SmsOutboxSerializer(serializers.ModelSerializer[SmsOutbox]):
    class Meta:
        model = SmsOutbox
        fields = ["id", "to", "sender", "text", "encoding", "parts", "status", "provider", "created_at"]
        read_only_fields = fields
