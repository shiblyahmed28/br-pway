"""br_org: serializers."""

from rest_framework import serializers


class BrConfigSerializer(serializers.Serializer[dict[str, object]]):
    demo_mode = serializers.BooleanField()
    default_lang = serializers.ChoiceField(choices=["bn", "en"])
    logo_url = serializers.CharField()
