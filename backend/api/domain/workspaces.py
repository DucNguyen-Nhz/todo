from django.db import transaction
from django.db.models import F
from django.utils import timezone

from api.domain import events, tree
from api.models import EventKind, Task, TaskEvent, Workspace
from core.errors import NotFound


def get_workspace(workspace_id: int) -> Workspace:
    workspace = Workspace.objects.filter(pk=workspace_id).first()
    if workspace is None:
        raise NotFound(f'workspace {workspace_id} not found')
    return workspace


def list_workspaces():
    return Workspace.objects.order_by(F('parent_id').asc(nulls_first=True), 'position', 'id')


def scope(workspace_id: int | None, include_children: bool = True) -> set[int] | None:
    """Ids a report covers; None = every workspace, deleted ones included."""
    if workspace_id is None:
        return None
    get_workspace(workspace_id)
    below = tree.descendants(Workspace.objects.only('id', 'parent_id'), workspace_id) if include_children else set()
    return {workspace_id} | below


def _lock_all() -> dict[int, Workspace]:
    """Changes to the workspace tree run one at a time, and not alongside changes to todos."""
    return {w.id: w for w in Workspace.objects.select_for_update().order_by('id')}


def _pick(rows: dict[int, Workspace], workspace_id: int) -> Workspace:
    if workspace_id not in rows:
        raise NotFound(f'workspace {workspace_id} not found')
    return rows[workspace_id]


@transaction.atomic
def create_workspace(label: str, parent_id: int | None = None, icon: str | None = None) -> Workspace:
    rows = _lock_all()
    if parent_id is not None:
        _pick(rows, parent_id)
    position = len(tree.siblings(rows.values(), parent_id))
    return Workspace.objects.create(label=label, parent_id=parent_id, icon=icon, position=position)


@transaction.atomic
def update_workspace(workspace_id: int, changes: dict) -> Workspace:
    workspace = _pick(_lock_all(), workspace_id)
    if changes:
        for field, value in changes.items():
            setattr(workspace, field, value)
        workspace.save(update_fields=list(changes))
    return workspace


@transaction.atomic
def move_workspace(workspace_id: int, parent_id: int | None, position: int) -> Workspace:
    rows = _lock_all()
    workspace = _pick(rows, workspace_id)
    if parent_id is not None:
        _pick(rows, parent_id)
    tree.move(rows.values(), workspace, parent_id, position)
    workspace.save(update_fields=['parent_id', 'position'])
    return workspace


@transaction.atomic
def delete_workspace(workspace_id: int) -> None:
    rows = _lock_all()
    workspace = _pick(rows, workspace_id)
    doomed = {workspace_id} | tree.descendants(rows.values(), workspace_id)
    now = timezone.now()
    TaskEvent.objects.bulk_create(
        events.build(task, EventKind.DELETED, {'cascade_from': workspace_id}, now)
        for task in Task.objects.filter(workspace_id__in=doomed).order_by('id')
    )
    remaining = tree.siblings(rows.values(), workspace.parent_id, without=workspace_id)
    workspace.delete()
    tree.renumber(remaining)
