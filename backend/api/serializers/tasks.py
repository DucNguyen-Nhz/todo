from rest_framework import serializers

from api.domain import recurrence
from api.models import Task, Urgency
from api.serializers.fields import BoolField, DayField, InputSerializer, IntField, TextField, UTCDateTimeField

MAX_EFFORT = 2**31 - 1


class TaskSerializer(serializers.ModelSerializer):
    completed_at = UTCDateTimeField()
    created_at = UTCDateTimeField()
    updated_at = UTCDateTimeField()

    class Meta:
        model = Task
        fields = [
            'id', 'workspace_id', 'parent_id', 'label', 'done', 'due', 'urgency', 'important', 'effort',
            'recurrence', 'notes', 'completed_at', 'position', 'created_at', 'updated_at',
        ]  # fmt: skip


class TaskInput(InputSerializer):
    """Fields shared by create and patch. Null clears a field, that is, sets its default."""

    label = TextField(max_length=500)
    due = DayField(allow_null=True, required=False)
    urgency = IntField(min_value=Urgency.LOW, max_value=Urgency.CRITICAL, allow_null=True, required=False)
    important = BoolField(allow_null=True, required=False)
    effort = IntField(min_value=0, max_value=MAX_EFFORT, allow_null=True, required=False)
    recurrence = TextField(max_length=10, allow_null=True, required=False, trim_whitespace=False)
    notes = TextField(allow_null=True, allow_blank=True, required=False, trim_whitespace=False)

    def validate_urgency(self, value):
        return Urgency.LOW.value if value is None else value

    def validate_important(self, value):
        return bool(value)

    def validate_notes(self, value):
        return value or ''

    def validate_recurrence(self, value):
        if value is not None and not recurrence.is_valid(value):
            raise serializers.ValidationError('must look like 1d, 2w, 1m or 1y')
        return value


class TaskCreate(TaskInput):
    workspace_id = IntField()
    parent_id = IntField(allow_null=True, required=False)


class TaskPatch(TaskInput):
    done = BoolField(required=False)
