from django.db import models
from django.db.models import Exists, OuterRef

from api.models.common import EventKind


class TaskEventQuerySet(models.QuerySet):
    def active(self):
        """Without completions that a later `reopened` event cancelled."""
        return self.filter(~Exists(TaskEvent.objects.filter(cancels_id=OuterRef('pk'))))


class TaskEvent(models.Model):
    """Append-only history. Plain ids instead of foreign keys: events outlive their todo and workspace."""

    todo_id = models.BigIntegerField()
    workspace_id = models.BigIntegerField()
    label = models.CharField(max_length=500)
    kind = models.CharField(max_length=16, choices=EventKind.choices)
    at = models.DateTimeField()
    data = models.JSONField(default=dict)
    # Copy of data.event_id of `reopened` events. Unique: a completion is cancelled once.
    cancels_id = models.BigIntegerField(blank=True, null=True, unique=True)

    objects = TaskEventQuerySet.as_manager()

    class Meta:
        indexes = [
            models.Index(fields=['workspace_id', 'at'], name='event_workspace_at'),
            models.Index(fields=['todo_id', 'at'], name='event_todo_at'),
            models.Index(fields=['kind', 'at'], name='event_kind_at'),
        ]
