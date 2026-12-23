from rest_framework import serializers

from api.models import TaskEvent
from api.serializers.fields import UTCDateTimeField


class TaskEventSerializer(serializers.ModelSerializer):
    at = UTCDateTimeField()

    class Meta:
        model = TaskEvent
        fields = ['id', 'todo_id', 'workspace_id', 'label', 'kind', 'at', 'data']
