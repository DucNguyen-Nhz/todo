from django.db import models


class Urgency(models.IntegerChoices):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class WorkspaceIcon(models.TextChoices):
    HOME = 'home'
    HEART = 'heart'
    CODE = 'code'
    PEOPLE = 'people'
    STAR = 'star'
    BOOK = 'book'
    CART = 'cart'
    FOLDER = 'folder'


class EventKind(models.TextChoices):
    CREATED = 'created'
    COMPLETED = 'completed'
    REOPENED = 'reopened'
    UPDATED = 'updated'
    MOVED = 'moved'
    DELETED = 'deleted'
