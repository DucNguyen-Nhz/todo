from rest_framework import serializers

from api.models import Workspace, WorkspaceIcon
from api.serializers.fields import InputSerializer, IntField, TextField, UTCDateTimeField


class WorkspaceSerializer(serializers.ModelSerializer):
    created_at = UTCDateTimeField()

    class Meta:
        model = Workspace
        fields = ['id', 'label', 'parent_id', 'icon', 'position', 'created_at']


class WorkspacePatch(InputSerializer):
    label = TextField(max_length=255)
    icon = serializers.ChoiceField(choices=WorkspaceIcon.values, allow_null=True, required=False)


class WorkspaceCreate(WorkspacePatch):
    parent_id = IntField(allow_null=True, required=False)
