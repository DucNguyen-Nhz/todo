"""Figures from the event log.

Days are grouped in Python: the database would need MySQL's time zone tables for it.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo

from django.utils import timezone

from api.domain.recurrence import add_months
from api.models import EventKind, Task, TaskEvent, Workspace


@dataclass
class Period:
    """The query parameters that all reports share."""

    start: date
    end: date  # inclusive
    tz: tzinfo
    tz_name: str
    workspaces: set[int] | None  # None = all

    @property
    def today(self) -> date:
        return timezone.now().astimezone(self.tz).date()

    def day(self, moment: datetime) -> date:
        return moment.astimezone(self.tz).date()

    def in_scope(self, rows):
        return rows if self.workspaces is None else rows.filter(workspace_id__in=self.workspaces)

    def events(self):
        first = datetime(self.start.year, self.start.month, self.start.day, tzinfo=self.tz)
        after = self.end + timedelta(days=1)
        last = datetime(after.year, after.month, after.day, tzinfo=self.tz)
        return self.in_scope(TaskEvent.objects.filter(at__gte=first, at__lt=last))

    def open_tasks(self):
        return self.in_scope(Task.objects.filter(done=False))


def _effort(events) -> int:
    return sum(e.data['effort'] or 0 for e in events if e.kind == EventKind.COMPLETED)


def _on_time(events) -> int:
    return sum(e.kind == EventKind.COMPLETED and e.data['on_time'] for e in events)


def _overdue(tasks, today: date) -> int:
    return sum(t.due is not None and t.due < today for t in tasks)


def summary(period: Period) -> dict:
    events = list(period.events().active())
    tasks = list(period.open_tasks())
    kinds = Counter(e.kind for e in events)
    return {
        'from': period.start.isoformat(),
        'to': period.end.isoformat(),
        'tz': period.tz_name,
        'created': kinds['created'],
        'completed': kinds['completed'],
        'reopened': kinds['reopened'],
        'deleted': kinds['deleted'],
        'completed_on_time': _on_time(events),
        'effort_completed_minutes': _effort(events),
        'open_now': len(tasks),
        'overdue_now': _overdue(tasks, period.today),
        'effort_open_minutes': sum(t.effort or 0 for t in tasks),
        'current_streak_days': _streak_days(period),
    }


def _streak_days(period: Period) -> int:
    """Days in a row with a completion, up to today, or yesterday if there is none yet today."""
    completions = period.in_scope(TaskEvent.objects.active().filter(kind=EventKind.COMPLETED))
    expected = period.today
    streak = 0
    for at in completions.order_by('-at').values_list('at', flat=True).iterator():
        day = period.day(at)
        if day > expected:
            continue  # another completion of a day already counted
        if day < expected:
            if streak or day < expected - timedelta(days=1):
                break
        streak += 1
        expected = day - timedelta(days=1)
    return streak


def timeseries(period: Period, bucket: str) -> dict:
    def start_of(day: date) -> date:
        if bucket == 'week':
            return day - timedelta(days=day.weekday())
        return day.replace(day=1) if bucket == 'month' else day

    groups = defaultdict(list)
    for event in period.events().active().filter(kind__in=[EventKind.CREATED, EventKind.COMPLETED]):
        groups[start_of(period.day(event.at))].append(event)

    points = []
    start = start_of(period.start)
    while start <= period.end:
        events = groups[start]
        points.append(
            {
                'start': start.isoformat(),
                'created': sum(e.kind == EventKind.CREATED for e in events),
                'completed': sum(e.kind == EventKind.COMPLETED for e in events),
                'effort_completed_minutes': _effort(events),
            }
        )
        start = add_months(start, 1) if bucket == 'month' else start + timedelta(days=7 if bucket == 'week' else 1)
    return {'bucket': bucket, 'points': points}


def per_workspace(period: Period) -> list[dict]:
    events, tasks = defaultdict(list), defaultdict(list)
    for event in period.events().active().filter(kind__in=[EventKind.CREATED, EventKind.COMPLETED]):
        events[event.workspace_id].append(event)
    for task in period.open_tasks():
        tasks[task.workspace_id].append(task)
    workspaces = Workspace.objects.order_by('id')
    if period.workspaces is not None:
        workspaces = workspaces.filter(pk__in=period.workspaces)
    return [
        {
            'workspace_id': w.id,
            'label': w.label,
            'parent_id': w.parent_id,
            'open_now': len(tasks[w.id]),
            'overdue_now': _overdue(tasks[w.id], period.today),
            'created': sum(e.kind == EventKind.CREATED for e in events[w.id]),
            'completed': sum(e.kind == EventKind.COMPLETED for e in events[w.id]),
            'effort_completed_minutes': _effort(events[w.id]),
        }
        for w in workspaces
    ]


def overdue(period: Period) -> list[tuple[Task, int]]:
    """Open todos past their due date and by how many days, the longest first."""
    today = period.today
    return [(t, (today - t.due).days) for t in period.open_tasks().filter(due__lt=today).order_by('due', 'id')]


def recurring(period: Period) -> list[dict]:
    tasks = list(period.open_tasks().filter(recurrence__isnull=False).order_by('id'))
    completions = defaultdict(list)
    events = TaskEvent.objects.active().filter(kind=EventKind.COMPLETED, todo_id__in=[t.id for t in tasks])
    for event in events.order_by('-at', '-id'):
        completions[event.todo_id].append(event)

    rows = []
    for task in tasks:
        newest_first = completions[task.id]
        in_period = [e for e in newest_first if period.start <= period.day(e.at) <= period.end]
        streak = 0
        for event in newest_first:
            if not event.data['on_time']:
                break
            streak += 1
        rows.append(
            {
                'todo_id': task.id,
                'label': task.label,
                'workspace_id': task.workspace_id,
                'recurrence': task.recurrence,
                'completions': len(in_period),
                'on_time': _on_time(in_period),
                'last_completed_at': newest_first[0].at if newest_first else None,
                'current_streak': streak,
            }
        )
    return rows
