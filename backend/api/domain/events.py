"""Writing the event log. Call inside the transaction of the change it describes."""

from datetime import date, datetime, tzinfo

from api.models import EventKind, Task, TaskEvent


def build(task: Task, kind: EventKind, data: dict, at: datetime) -> TaskEvent:
    return TaskEvent(
        todo_id=task.id, workspace_id=task.workspace_id, label=task.label, kind=kind, at=at, data=data
    )


def record(task: Task, kind: EventKind, data: dict, at: datetime) -> None:
    build(task, kind, data, at).save(force_insert=True)


def record_completed(task: Task, tz: tzinfo, at: datetime, next_due: date | None = None) -> None:
    record(
        task,
        EventKind.COMPLETED,
        {
            'due': iso(task.due),
            'effort': task.effort,
            'on_time': task.due is None or at.astimezone(tz).date() <= task.due,
            'recurring': next_due is not None,
            'next_due': iso(next_due),
            'recurrence': task.recurrence,
            'parent_label': task.parent.label if task.parent else None,
        },
        at,
    )


def record_reopened(task: Task, completed: TaskEvent | None, at: datetime) -> None:
    event = build(task, EventKind.REOPENED, {'event_id': completed.id if completed else None}, at)
    event.cancels_id = completed.id if completed else None
    event.save(force_insert=True)


def iso(day: date | None) -> str | None:
    return day.isoformat() if day else None
