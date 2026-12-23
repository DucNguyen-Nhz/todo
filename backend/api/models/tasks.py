from django.db import models

from api.models.common import Urgency
from api.models.workspace import Workspace


class Task(models.Model):
    """A todo, or a subtask when it has a parent."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name='tasks')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, blank=True, null=True, related_name='children')
    position = models.PositiveIntegerField(default=0)

    label = models.CharField(max_length=500)
    notes = models.TextField(blank=True, default='')
    done = models.BooleanField(default=False, db_index=True)
    due = models.DateField(blank=True, null=True)
    urgency = models.PositiveSmallIntegerField(choices=Urgency.choices, default=Urgency.LOW)
    important = models.BooleanField(default=False)
    effort = models.PositiveIntegerField(blank=True, null=True)  # minutes
    recurrence = models.CharField(max_length=10, blank=True, null=True)  # 1d, 2w, 1m, 1y

    completed_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.label
