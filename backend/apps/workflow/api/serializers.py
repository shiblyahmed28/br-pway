from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.accounts.models import User
from core.common.api.fields import UTCDateTimeField

from .. import registry
from ..models import ActionKind, ApprovalAction, ApprovalInstance, ApprovalStep, ApprovalWorkflow, StepMode
from ..services import engine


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
            "requester_name", "status", "current_step", "step_count", "created_at", "link", "document_version",
        )  # fmt: skip

    def get_link(self, instance: ApprovalInstance) -> str:
        kind = registry.get(instance.document_type)
        return kind.link(instance.document_id) if kind else ""

    def get_step_count(self, instance: ApprovalInstance) -> int:
        return len(instance.steps)


class PersonSerializer(serializers.Serializer[dict[str, Any]]):
    id = serializers.UUIDField()
    name = serializers.CharField()


class StepPeopleSerializer(serializers.Serializer[dict[str, Any]]):
    order = serializers.IntegerField()
    mode = serializers.ChoiceField(choices=StepMode.choices)
    needed = serializers.IntegerField()
    approvers = PersonSerializer(many=True)


def step_people(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Steps as the engine keeps them, with the people named."""
    ids = {x for step in steps for x in step["approvers"]}
    names = {str(u.pk): u.display_name for u in User.objects.filter(pk__in=ids)}
    return [
        {
            "order": step["order"],
            "mode": step["mode"],
            "needed": engine.needed(step),
            "approvers": [{"id": x, "name": names.get(x, "")} for x in step["approvers"]],
        }
        for step in steps
    ]


class DocumentQuerySerializer(serializers.Serializer[dict[str, Any]]):
    document_type = serializers.CharField(max_length=40)
    document_id = serializers.UUIDField()
    warehouse = serializers.UUIDField()


class PreviewSerializer(serializers.Serializer[dict[str, Any]]):
    document_type = serializers.CharField(max_length=40)
    warehouse = serializers.UUIDField()
    requester = serializers.UUIDField(required=False, allow_null=True, default=None)
    value = serializers.DecimalField(max_digits=20, decimal_places=6, required=False, allow_null=True, default=None)
    category_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list, max_length=50)


class PreviewResultSerializer(serializers.Serializer[dict[str, Any]]):
    workflow = WorkflowSerializer(allow_null=True)
    auto_approved = serializers.BooleanField()
    steps = StepPeopleSerializer(many=True)


class InstanceDetailSerializer(InstanceSerializer):
    actions = ActionSerializer(many=True)
    steps = serializers.SerializerMethodField()
    waiting_on = serializers.ListField(child=serializers.UUIDField())
    mine = serializers.SerializerMethodField()  # it waits for the one who reads
    workflow_name = serializers.SerializerMethodField()

    class Meta(InstanceSerializer.Meta):
        fields = (*InstanceSerializer.Meta.fields, "steps", "waiting_on", "mine", "actions", "workflow_name")  # type: ignore[assignment]

    def get_mine(self, instance: ApprovalInstance) -> bool:
        return self.context["request"].user.pk in instance.waiting_on

    def get_workflow_name(self, instance: ApprovalInstance) -> dict[str, str] | None:
        chain = instance.workflow
        return {"en": chain.name_en, "bn": chain.name_bn} if chain else None

    @extend_schema_field(StepPeopleSerializer(many=True))
    def get_steps(self, instance: ApprovalInstance) -> list[dict[str, Any]]:
        return step_people(instance.steps)


class DocumentApprovalsSerializer(serializers.Serializer[dict[str, Any]]):
    needs_approval = serializers.BooleanField()
    results = InstanceDetailSerializer(many=True)


class SubmitSerializer(serializers.Serializer[dict[str, Any]]):
    document_type = serializers.CharField(max_length=40)
    document_id = serializers.UUIDField()


class ActSerializer(serializers.Serializer[dict[str, Any]]):
    action = serializers.ChoiceField(choices=ActionKind.choices)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    delegate_to = serializers.UUIDField(required=False, allow_null=True, default=None)
