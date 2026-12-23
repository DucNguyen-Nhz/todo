"""Data models mirroring the REST contract in API.md."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass
class Workspace:
    id: int
    label: str
    parent_id: int | None = None
    position: int = 0
    created_at: str | None = None
    icon: str | None = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Workspace":
        return cls(
            id=int(data["id"]),
            label=data["label"],
            parent_id=data.get("parent_id"),
            position=int(data.get("position", 0)),
            created_at=data.get("created_at"),
            icon=data.get("icon"),
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "parent_id": self.parent_id,
            "icon": self.icon,
            "position": self.position,
            "created_at": self.created_at,
        }


@dataclass
class Todo:
    id: int
    workspace_id: int
    label: str
    parent_id: int | None = None
    done: bool = False
    due: date | None = None
    urgency: int = 1
    effort: int | None = None
    recurrence: str | None = None
    position: int = 0
    created_at: str | None = None
    updated_at: str | None = None
    important: bool = False
    notes: str = ""
    completed_at: str | None = None
    # Client-only flag for a not-yet-saved row (inline "add").
    draft: bool = field(default=False, compare=False, repr=False)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Todo":
        due = data.get("due")
        return cls(
            id=int(data["id"]),
            workspace_id=int(data["workspace_id"]),
            label=data["label"],
            parent_id=data.get("parent_id"),
            done=bool(data.get("done", False)),
            due=date.fromisoformat(due) if due else None,
            urgency=int(data.get("urgency") or 1),
            effort=data.get("effort"),
            recurrence=data.get("recurrence"),
            position=int(data.get("position", 0)),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
            important=bool(data.get("important", False)),
            notes=data.get("notes") or "",
            completed_at=data.get("completed_at"),
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "parent_id": self.parent_id,
            "label": self.label,
            "done": self.done,
            "due": self.due.isoformat() if self.due else None,
            "urgency": self.urgency,
            "effort": self.effort,
            "recurrence": self.recurrence,
            "position": self.position,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "important": self.important,
            "notes": self.notes,
            "completed_at": self.completed_at,
        }


@dataclass
class Completion:
    """A `completed` event."""

    id: int
    todo_id: int
    workspace_id: int
    label: str
    at: datetime  # local time
    due: date | None
    effort: int | None
    on_time: bool
    recurrence: str | None
    parent_label: str | None
    recurring: bool = False

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Completion":
        d = data["data"]
        return cls(
            id=int(data["id"]),
            todo_id=int(data["todo_id"]),
            workspace_id=int(data["workspace_id"]),
            label=data["label"],
            at=datetime.fromisoformat(data["at"]).astimezone(),
            due=date.fromisoformat(d["due"]) if d.get("due") else None,
            effort=d.get("effort"),
            on_time=bool(d["on_time"]),
            recurrence=d.get("recurrence"),
            parent_label=d.get("parent_label"),
            recurring=bool(d.get("recurring")),
        )
