from rest_framework import serializers

from core.common.api.fields import UTCDateTimeField


class MeSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    username = serializers.CharField()
    email = serializers.CharField(allow_blank=True)
    display_name = serializers.CharField(allow_blank=True)
    is_active = serializers.BooleanField()
    is_super_admin = serializers.BooleanField()
    last_login_at = UTCDateTimeField(allow_null=True)
    organizations = serializers.ListField(child=serializers.DictField(), help_text="Memberships (1.1).")
    permissions = serializers.ListField(
        child=serializers.DictField(), help_text="Effective permissions per scope (1.4)."
    )
