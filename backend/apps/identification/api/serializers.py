from __future__ import annotations

from typing import Any

from rest_framework import serializers

from ..models import LabelPrintJob, LabelTemplate, PrintFormat
from ..services import printing, templates

WRITABLE = (
    "code", "name_en", "name_bn", "layout", "width_mm", "height_mm", "columns", "rows", "symbology", "language",
    "fields", "is_active",
)  # fmt: skip


class TemplateSerializer(serializers.ModelSerializer[LabelTemplate]):
    class Meta:
        model = LabelTemplate
        fields = ("id", "version", *WRITABLE)
        read_only_fields = ("id", "version")
        validators: list[Any] = []  # the code's uniqueness is the service's 409

    def get_fields(self) -> dict[str, Any]:
        found = super().get_fields()
        # a serializer cannot declare an attribute called `fields`
        found["fields"] = serializers.ListField(child=serializers.ChoiceField(choices=templates.FIELDS))
        return found


class TargetSerializer(serializers.Serializer[Any]):
    type = serializers.ChoiceField(choices=printing.TYPES)
    id = serializers.UUIDField()


class PrintSerializer(serializers.Serializer[Any]):
    template = serializers.UUIDField()
    format = serializers.ChoiceField(choices=PrintFormat.values, default=PrintFormat.PDF)
    copies = serializers.IntegerField(min_value=1, max_value=100, default=1)
    targets = TargetSerializer(many=True, allow_empty=False, max_length=printing.MAX_LABELS)  # type: ignore[call-arg]


class PreviewSerializer(serializers.Serializer[Any]):
    html = serializers.CharField()


class JobSerializer(serializers.ModelSerializer[LabelPrintJob]):
    template_code = serializers.CharField(source="template.code")
    printed_by = serializers.SerializerMethodField()

    class Meta:
        model = LabelPrintJob
        fields = ("id", "created_at", "template_code", "format", "copies", "label_count", "targets", "printed_by")

    def get_printed_by(self, job: LabelPrintJob) -> str:
        return (job.created_by.display_name or job.created_by.username) if job.created_by else ""


class ScanSerializer(serializers.Serializer[Any]):
    value = serializers.CharField(max_length=300, trim_whitespace=False)


class FoundSerializer(serializers.Serializer[Any]):
    target_type = serializers.ChoiceField(choices=("ITEM", "LOT", "UNIT", "LOCATION"))
    value = serializers.CharField()
    item_id = serializers.UUIDField(allow_null=True)
    item_code = serializers.CharField()
    item_name_en = serializers.CharField()
    item_name_bn = serializers.CharField()
    tracking_mode = serializers.CharField()
    lot_id = serializers.UUIDField(allow_null=True)
    lot_no = serializers.CharField()
    unit_id = serializers.UUIDField(allow_null=True)
    oid = serializers.CharField()
    location_id = serializers.UUIDField(allow_null=True)
    location_code = serializers.CharField()
    warehouse_id = serializers.UUIDField(allow_null=True)
