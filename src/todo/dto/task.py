from typing import Set
from datetime import datetime
from dataclasses import dataclass


@dataclass
class Task:
    id: int | None = None
    label: str | None = None
    duedate: datetime | None = None
    priority: int | None = None
    parent: int | None = None 
    created_at: datetime | None = None

@dataclass
class Group:

    id: int | None = None
    label: str | None = None
    description: str | None = None
    parent: int | None = None
    priority: int | None = None 
    created_at: datetime | None = None


@dataclass
class Config:

    ...
