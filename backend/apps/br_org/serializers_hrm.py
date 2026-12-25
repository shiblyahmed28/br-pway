"""Mini HRM serializers (input checks and output shape only)."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from . import selectors
from .models import Designation, Employee, Gang, OtpChannelPref, Section, StaffType


class DesignationSerializer(serializers.ModelSerializer[Designation]):
    class Meta:
        model = Designation
        fields = ("id", "code", "name_bn", "name_en", "staff_type", "sort", "is_active")


class DesignationWriteSerializer(serializers.Serializer[dict[str, Any]]):
    code = serializers.CharField(max_length=20, required=False)
    name_bn = serializers.CharField(max_length=100, required=False)
    name_en = serializers.CharField(max_length=100, required=False)
    staff_type = serializers.ChoiceField(choices=StaffType.choices, required=False)
    sort = serializers.IntegerField(required=False, min_value=0, max_value=32000)
    is_active = serializers.BooleanField(required=False)


class SectionSerializer(serializers.ModelSerializer[Section]):
    office = serializers.CharField(source="office.key")

    class Meta:
        model = Section
        fields = ("id", "office", "name_bn", "name_en", "km_from", "km_to", "is_active")


class SectionWriteSerializer(serializers.Serializer[dict[str, Any]]):
    office = serializers.CharField(max_length=40, required=False)
    name_bn = serializers.CharField(max_length=150, required=False)
    name_en = serializers.CharField(max_length=150, required=False)
    km_from = serializers.DecimalField(max_digits=8, decimal_places=3, required=False, allow_null=True)
    km_to = serializers.DecimalField(max_digits=8, decimal_places=3, required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class GangSerializer(serializers.ModelSerializer[Gang]):
    office = serializers.CharField(source="office.key")
    section = serializers.UUIDField(source="section_id")
    section_name_bn = serializers.CharField(source="section.name_bn")
    section_name_en = serializers.CharField(source="section.name_en")

    class Meta:
        model = Gang
        fields = (
            "id", "office", "section", "section_name_bn", "section_name_en", "number", "km_from", "km_to",
            "mate_count", "keyman_count", "wayman_count", "is_active",
        )  # fmt: skip


class GangWriteSerializer(serializers.Serializer[dict[str, Any]]):
    section = serializers.UUIDField(required=False)
    number = serializers.CharField(max_length=8, required=False)
    km_from = serializers.DecimalField(max_digits=8, decimal_places=3, required=False, allow_null=True)
    km_to = serializers.DecimalField(max_digits=8, decimal_places=3, required=False, allow_null=True)
    mate_count = serializers.IntegerField(required=False)
    keyman_count = serializers.IntegerField(required=False)
    wayman_count = serializers.IntegerField(required=False)
    is_active = serializers.BooleanField(required=False)


class EmployeeSerializer(serializers.ModelSerializer[Employee]):
    designation = serializers.CharField(source="designation.code")
    designation_name_bn = serializers.CharField(source="designation.name_bn")
    designation_name_en = serializers.CharField(source="designation.name_en")
    office = serializers.CharField(source="office.key")
    gang = serializers.CharField(source="gang.number", default=None)
    has_login = serializers.SerializerMethodField()
    username = serializers.CharField(source="user.username", default=None)
    user_id = serializers.UUIDField(default=None)
    photo_id = serializers.UUIDField(default=None)  # an attachment id: core's download route opens it
    signature_id = serializers.UUIDField(default=None)
    login_active = serializers.BooleanField(source="user.is_active", default=None)
    roles = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = (
            "id", "employee_no", "name_bn", "name_en", "designation", "designation_name_bn", "designation_name_en",
            "office", "gang", "staff_type", "mobile", "email", "otp_channel_pref", "is_active", "has_login",
            "username", "user_id", "login_active", "roles", "photo_id", "signature_id",
        )  # fmt: skip

    def get_roles(self, obj: Employee) -> list[dict[str, str]]:
        """The roles the person holds now (`roles_by_user` in the context saves one query per row on a list)."""
        if obj.user_id is None:
            return []
        known = self.context.get("roles_by_user")
        return (
            known.get(obj.user_id, [])
            if known is not None
            else selectors.roles_by_user([obj.user_id]).get(obj.user_id, [])
        )

    def get_has_login(self, obj: Employee) -> bool:
        return obj.user_id is not None


class EmployeeWriteSerializer(serializers.Serializer[dict[str, Any]]):
    """`designation` is a code, `office` a key, `gang` a number inside that office."""

    employee_no = serializers.CharField(max_length=30, required=False, allow_null=True, allow_blank=True)
    name_bn = serializers.CharField(max_length=200, required=False)
    name_en = serializers.CharField(max_length=200, required=False)
    designation = serializers.CharField(max_length=20, required=False)
    office = serializers.CharField(max_length=40, required=False)
    gang = serializers.CharField(max_length=8, required=False, allow_null=True, allow_blank=True)
    staff_type = serializers.ChoiceField(choices=StaffType.choices, required=False)
    mobile = serializers.CharField(max_length=30, required=False, allow_null=True, allow_blank=True)
    email = serializers.CharField(max_length=254, required=False, allow_null=True, allow_blank=True)
    otp_channel_pref = serializers.ChoiceField(choices=OtpChannelPref.choices, required=False)
    is_active = serializers.BooleanField(required=False)


class LoginRolesSerializer(serializers.Serializer[dict[str, Any]]):
    roles = serializers.ListField(child=serializers.CharField(max_length=60), allow_empty=False)


class LoginCreateSerializer(serializers.Serializer[dict[str, Any]]):
    employee = serializers.UUIDField()
    roles = serializers.ListField(child=serializers.CharField(max_length=60), allow_empty=False)
