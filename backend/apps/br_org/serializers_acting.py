"""Shapes of the acting persons and of a store going live."""

from __future__ import annotations

from typing import Any

from django.utils import timezone
from rest_framework import serializers

from . import services_acting
from .models import ActingAssignment, Employee


class CheckSerializer(serializers.Serializer[dict[str, Any]]):
    code = serializers.CharField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField()
    ok = serializers.BooleanField()


class ReadinessSerializer(serializers.Serializer[dict[str, Any]]):
    status = serializers.CharField()
    live_since = serializers.DateTimeField(allow_null=True)
    checks = CheckSerializer(many=True)


class ActingWriteSerializer(serializers.Serializer[dict[str, Any]]):
    office = serializers.CharField(max_length=40)
    post = serializers.CharField(max_length=20)
    person = serializers.UUIDField()
    starts_on = serializers.DateField()
    ends_on = serializers.DateField()
    reason = serializers.CharField(max_length=300, allow_blank=True)


class ActingSerializer(serializers.ModelSerializer[ActingAssignment]):
    office = serializers.CharField(source="office.key")
    office_name_bn = serializers.CharField(source="office.name_bn")
    office_name_en = serializers.CharField(source="office.name_en")
    person_bn = serializers.SerializerMethodField()
    person_en = serializers.SerializerMethodField()
    absent_bn = serializers.SerializerMethodField()
    absent_en = serializers.SerializerMethodField()
    state = serializers.SerializerMethodField()
    may_end = serializers.SerializerMethodField()

    class Meta:
        model = ActingAssignment
        fields = (
            "id", "office", "office_name_bn", "office_name_en", "post", "person_bn", "person_en", "absent_bn",
            "absent_en", "starts_on", "ends_on", "reason", "ended_at", "state", "may_end",
        )  # fmt: skip

    def _name(self, user: Any, lang: str) -> str:
        if user is None:
            return ""
        employee: Employee | None = self.context["people"].get(user.pk)
        return str(getattr(employee, f"name_{lang}")) if employee else str(user.display_name)

    def get_person_bn(self, obj: ActingAssignment) -> str:
        return self._name(obj.person, "bn")

    def get_person_en(self, obj: ActingAssignment) -> str:
        return self._name(obj.person, "en")

    def get_absent_bn(self, obj: ActingAssignment) -> str:
        return self._name(obj.absent, "bn")

    def get_absent_en(self, obj: ActingAssignment) -> str:
        return self._name(obj.absent, "en")

    def get_state(self, obj: ActingAssignment) -> str:
        today = timezone.localdate()
        if obj.ended_at is not None or obj.ends_on < today:
            return "OVER"
        return "PLANNED" if obj.starts_on > today else "NOW"

    def get_may_end(self, obj: ActingAssignment) -> bool:
        return self.get_state(obj) != "OVER" and services_acting.may_name(self.context["actor"], obj.office)


def acting_data(rows: list[ActingAssignment], actor: Any) -> list[dict[str, Any]]:
    ids = {pk for r in rows for pk in (r.person_id, r.absent_id) if pk}
    people = {e.user_id: e for e in Employee.objects.filter(user__in=ids)}
    return list(ActingSerializer(rows, many=True, context={"actor": actor, "people": people}).data)
