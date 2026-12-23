from datetime import date, datetime, tzinfo

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from api.domain import events, tree
from api.domain.recurrence import next_due
from api.domain.workspaces import get_workspace
from api.models import EventKind, Task, TaskEvent, Workspace
from core.errors import Conflict, Invalid, NotFound

SORT_KEYS = {
    'position': lambda t: (t.position, t.id),
    'due': lambda t: (t.due is None, t.due or date.max, t.position),
    'urgency': lambda t: (-t.urgency, t.position),
    'label': lambda t: (t.label.lower(), t.position),
    'created': lambda t: (t.created_at, t.id),
}


# ---- reading ---------------------------------------------------------------


def list_all(done: bool | None = None):
    tasks = Task.objects.order_by(F('due').asc(nulls_last=True), '-urgency', 'id')
    return tasks if done is None else tasks.filter(done=done)


def list_in_workspace(
    workspace_id: int, sort: str = 'position', q: str | None = None, done_since: datetime | None = None
) -> list[Task]:
    """Depth first, siblings ordered by `sort`."""
    get_workspace(workspace_id)
    by_id = {t.id: t for t in Task.objects.filter(workspace_id=workspace_id)}
    keep = set(by_id)
    if done_since:
        keep -= _finished_before(by_id.values(), done_since)
    if q:
        needle = q.lower()
        keep = {i for t in by_id.values() if t.id in keep and needle in t.label.lower() for i in _with_ancestors(t, by_id)}

    children: dict[int | None, list[Task]] = {}
    for task_id in keep:
        children.setdefault(by_id[task_id].parent_id, []).append(by_id[task_id])
    out: list[Task] = []
    # A stack instead of recursion: nesting depth is not limited.
    stack = sorted(children.get(None, []), key=SORT_KEYS[sort], reverse=True)
    while stack:
        task = stack.pop()
        out.append(task)
        stack.extend(sorted(children.get(task.id, []), key=SORT_KEYS[sort], reverse=True))
    return out


def _with_ancestors(task: Task, by_id: dict[int, Task]):
    current: Task | None = task
    while current is not None:
        yield current.id
        current = by_id.get(current.parent_id)


def _finished_before(tasks, moment: datetime) -> set[int]:
    """Top-level todos, with their subtasks, that were completely done before `moment`."""
    out: set[int] = set()
    by_id = {t.id: t for t in tasks}
    for root in tree.siblings(tasks, None):
        if not root.done:
            continue
        ids = {root.id} | tree.descendants(tasks, root.id)
        if all(by_id[i].done and by_id[i].completed_at < moment for i in ids):
            out |= ids
    return out


# ---- changing --------------------------------------------------------------


def _lock(task_id: int) -> Task:
    """The task, with its workspace locked: changes within one workspace run one at a time."""
    workspace_id = Task.objects.filter(pk=task_id).values_list('workspace_id', flat=True).first()
    if workspace_id is not None:
        Workspace.objects.select_for_update().filter(pk=workspace_id).first()
        task = Task.objects.filter(pk=task_id).first()  # may be gone after waiting for the lock
        if task is not None:
            return task
    raise NotFound(f'todo {task_id} not found')


def _parent(parent_id: int) -> Task:
    parent = Task.objects.filter(pk=parent_id).first()
    if parent is None:
        raise Invalid(f'parent todo {parent_id} does not exist')
    return parent


@transaction.atomic
def create_task(workspace_id: int, parent_id: int | None = None, **fields) -> Task:
    if Workspace.objects.select_for_update().filter(pk=workspace_id).first() is None:
        raise NotFound(f'workspace {workspace_id} not found')
    if parent_id is not None and _parent(parent_id).workspace_id != workspace_id:
        raise Invalid('parent todo is in another workspace')
    position = Task.objects.filter(workspace_id=workspace_id, parent_id=parent_id).count()
    task = Task.objects.create(workspace_id=workspace_id, parent_id=parent_id, position=position, **fields)
    data = {
        'parent_id': parent_id,
        'due': events.iso(task.due),
        'urgency': task.urgency,
        'effort': task.effort,
        'recurrence': task.recurrence,
    }
    events.record(task, EventKind.CREATED, data, task.created_at)
    return task


@transaction.atomic
def update_task(task_id: int, fields: dict, tz: tzinfo) -> Task:
    task = _lock(task_id)
    now = timezone.now()
    done = fields.pop('done', task.done)
    changes = {}
    for field, new in fields.items():
        old = getattr(task, field)
        if old != new:
            changes[field] = [_json(old), _json(new)]
            setattr(task, field, new)
    if changes:
        events.record(task, EventKind.UPDATED, {'changes': changes}, now)
    _set_done(task, done, tz, now)
    task.save()
    return task


@transaction.atomic
def toggle_task(task_id: int, tz: tzinfo) -> Task:
    task = _lock(task_id)
    now = timezone.now()
    if task.done or not task.recurrence:
        _set_done(task, not task.done, tz, now)
    else:
        today = now.astimezone(tz).date()
        due = next_due(task.due or today, task.recurrence, today)
        events.record_completed(task, tz, now, next_due=due)
        task.due = due
    task.save()
    return task


def _set_done(task: Task, done: bool, tz: tzinfo, now: datetime) -> None:
    if task.done == done:
        return
    if done:
        events.record_completed(task, tz, now)
    else:
        completions = TaskEvent.objects.active().filter(todo_id=task.id, kind=EventKind.COMPLETED)
        events.record_reopened(task, completions.order_by('-id').first(), now)
    task.done = done
    task.completed_at = now if done else None


@transaction.atomic
def move_task(task_id: int, parent_id: int | None, position: int) -> Task:
    task = _lock(task_id)
    if parent_id is not None and _parent(parent_id).workspace_id != task.workspace_id:
        raise Conflict('parent todo is in another workspace')
    before = {'parent_id': task.parent_id, 'position': task.position}
    rows = [task, *Task.objects.filter(workspace_id=task.workspace_id).exclude(pk=task.id)]
    tree.move(rows, task, parent_id, position)
    task.save()
    after = {'parent_id': task.parent_id, 'position': task.position}
    events.record(task, EventKind.MOVED, {'from': before, 'to': after}, task.updated_at)
    return task


@transaction.atomic
def delete_task(task_id: int) -> None:
    task = _lock(task_id)
    rows = list(Task.objects.filter(workspace_id=task.workspace_id).order_by('id'))
    doomed = {task_id} | tree.descendants(rows, task_id)
    now = timezone.now()
    TaskEvent.objects.bulk_create(
        events.build(t, EventKind.DELETED, {'cascade_from': None if t.id == task_id else task_id}, now)
        for t in rows
        if t.id in doomed
    )
    remaining = tree.siblings(rows, task.parent_id, without=task_id)
    task.delete()
    tree.renumber(remaining)


@transaction.atomic
def reopen_event(event_id: int) -> Task:
    """Undo one completion: the todo is open again, a recurring one gets its old due date back."""
    event = TaskEvent.objects.filter(pk=event_id).first()
    if event is None:
        raise NotFound(f'event {event_id} not found')
    task = _lock(event.todo_id)
    active = event.kind == EventKind.COMPLETED and not TaskEvent.objects.filter(cancels_id=event_id).exists()
    if not active or not (event.data['recurring'] or task.done):
        raise Conflict('not an active completion')
    events.record_reopened(task, event, timezone.now())
    if event.data['recurring']:
        task.due = date.fromisoformat(event.data['due']) if event.data['due'] else None
    else:
        task.done = False
        task.completed_at = None
    task.save()
    return task


def _json(value):
    return value.isoformat() if isinstance(value, date) else value
