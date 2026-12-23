from django.db import models

from api.models.common import WorkspaceIcon


class Workspace(models.Model):

    parent = models.ForeignKey('self', on_delete=models.CASCADE, blank=True, null=True, related_name='children')
    label = models.CharField(max_length=255)
    icon = models.CharField(max_length=16, choices=WorkspaceIcon.choices, blank=True, null=True)
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.label
