from __future__ import annotations

from typing import Any

from rest_framework import serializers

from core.common.api.fields import UTCDateTimeField

from .. import registry
from ..models import ActionKind, ApprovalAction, ApprovalInstance, ApprovalStep, ApprovalWorkflow, StepMode


class StepSerializer(serializers.ModelSerializer[ApprovalStep]):
    roles = serializers.SerializerMethodField()
    users = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalStep
        fields = ("order", "mode", "min_approvals", "org_unit_head", "permission_holders", "roles", "users")

    def get_roles(self, step: ApprovalStep) -> list[str]:
        return sorted(str(x.role_id) for x in step.roles.all())

    def get_users(self, step: ApprovalStep) -> list[str]:
        return sorted(str(x.user_id) for x in step.users.all())


class WorkflowSerializer(serializers.ModelSerializer[ApprovalWorkflow]):
    steps = StepSerializer(many=True, read_only=True)

    class Meta:
        model = ApprovalWorkflow
        fields = (
            "id", "document_type", "name_en", "name_bn", "priority", "conditions", "is_active", "version", "steps",
        )  # fmt: skip


class StepInputSerializer(serializers.Serializer[dict[str, Any]]):
    mode = serializers.ChoiceField(choices=StepMode.choices, default=StepMode.ANY_ONE)
    min_approvals = serializers.IntegerField(min_value=1, max_value=50, default=1)
    org_unit_head = serializers.BooleanField(default=False)
    permission_holders = serializers.BooleanField(default=False)
    roles = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=50)
    users = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=50)


class WorkflowInputSerializer(serializers.Serializer[dict[str, Any]]):
    document_type = serializers.CharField(max_length=40)
    name_en = serializers.CharField(max_length=200)
    name_bn = serializers.CharField(max_length=200, required=False, allow_blank=True)
    priority = serializers.IntegerField(min_value=0, max_value=100000, required=False)
    conditions = serializers.DictField(required=False)
    steps = StepInputSerializer(many=True)


class ActionSerializer(serializers.ModelSerializer[ApprovalAction]):
    at = UTCDateTimeField(source="created_at")
    actor_name = serializers.CharField(source="actor.display_name")
    delegated_to_name = serializers.CharField(source="delegated_to.display_name", default=None)

    class Meta:
        model = ApprovalAction
        fields = ("id", "step", "actor", "actor_name", "action", "comment", "delegated_to_name", "at")


class InstanceSerializer(serializers.ModelSerializer[ApprovalInstance]):
    requester_name = serializers.CharField(source="requester.display_name", default=None)
    warehouse_code = serializers.CharField(source="warehouse.code", default=None)
    created_at = UTCDateTimeField()
    link = serializers.SerializerMethodField()
    step_count = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalInstance
        fields = (
            "id", "document_type", "document_id", "document_number", "warehouse", "warehouse_code", "requester",
            "requester_name", "status", "current_step", "step_count", "created_at", "link",
        )  # fmt: skip

    def get_link(self, instance: ApprovalInstance) -> str:
        kind = registry.get(instance.document_type)
        return kind.link(instance.document_id) if kind else ""

    def get_step_count(self, instance: ApprovalInstance) -> int:
        return len(instance.steps)


class InstanceDetailSerializer(InstanceSerializer):
    actions = ActionSerializer(many=True)
    steps = serializers.JSONField()
    waiting_on = serializers.ListField(child=serializers.UUIDField())
    mine = serializers.SerializerMethodField()  # it waits for the one who reads

    class Meta(InstanceSerializer.Meta):
        fields = (*InstanceSerializer.Meta.fields, "steps", "waiting_on", "mine", "actions")  # type: ignore[assignment]

    def get_mine(self, instance: ApprovalInstance) -> bool:
        return self.context["request"].user.pk in instance.waiting_on


class SubmitSerializer(serializers.Serializer[dict[str, Any]]):
    document_type = serializers.CharField(max_length=40)
    document_id = serializers.UUIDField()


class ActSerializer(serializers.Serializer[dict[str, Any]]):
    action = serializers.ChoiceField(choices=ActionKind.choices)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    delegate_to = serializers.UUIDField(required=False, allow_null=True, default=None)
