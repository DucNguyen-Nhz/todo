"""The non-list views: priority matrix, log of finished todos, summary."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any, Generic, TypeVar

from rich.style import Style
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Digits, Static

from ..api.models import Completion, Todo
from ..utils.dates import format_due, format_effort, is_overdue
from . import theme
from .keys import bindings

if TYPE_CHECKING:
    from .app import TodoApp

# Order = number key.
VIEWS = ("list", "matrix", "log", "summary")

URGENT_DAYS = 3
URGENT_LEVEL = 3
ALL_TIME = date(1970, 1, 1)
HEATMAP_WEEKS = 26
HEAT = (theme.CURSOR_BG, "#4e6356", "#698a6d", "#8bbc8a", theme.GREEN)

DIM = Style(color=theme.DIM)
MUTED = Style(color=theme.MUTED)


def tabs_markup(active: str) -> str:
    """Header tabs: `1:list  2:matrix ...`, clickable, the active one highlighted."""
    parts = []
    for n, name in enumerate(VIEWS, start=1):
        label = f" {n}:{name} "
        if name == active:
            label = f"[b {theme.ACCENT} on {theme.CURSOR_BG}]{label}[/]"
        parts.append(f"[@click=app.show_view('{name}')]{label}[/]")
    return "".join(parts)


# --------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def quadrant(todo: Todo, today: date) -> str:
    """Box of the priority matrix (API.md "Priority matrix")."""
    urgent = todo.urgency >= URGENT_LEVEL or (todo.due is not None and todo.due <= today + timedelta(days=URGENT_DAYS))
    if todo.important:
        return "do" if urgent else "schedule"
    return "quick" if urgent else "drop"


def heat_level(count: int) -> int:
    """0, 1, 2, 3-4, 5+ → 0..4."""
    return min(count, 2) if count <= 2 else 3 if count <= 4 else 4


def heatmap_start(today: date) -> date:
    """Monday of the first of HEATMAP_WEEKS weeks, the last one being the current week."""
    return today - timedelta(days=today.weekday(), weeks=HEATMAP_WEEKS - 1)


def total_effort(todos: Iterable[Todo]) -> int:
    return sum(t.effort or 0 for t in todos)


def columns(left: Text, right: list[tuple[str, int, Style]], width: int) -> Text:
    """`left` takes what the fixed-width `right` cells leave over."""
    rest = max(8, width - sum(w for _, w, _ in right))
    left.truncate(rest - 1, overflow="ellipsis")
    left.pad_right(rest - left.cell_len)
    for text, w, style in right:
        cell = Text(text, style=style)
        cell.truncate(w - 1, overflow="ellipsis")
        cell.pad_right(w - cell.cell_len)
        left.append_text(cell)
    return left


def due_cell(todo: Todo, today: date) -> tuple[str, int, Style]:
    if is_overdue(todo.due, today=today):
        return f"⚠ {format_due(todo.due, today)}", 10, Style(color=theme.RED)
    return format_due(todo.due, today), 10, DIM if todo.due is None else Style()


def urgency_cell(todo: Todo) -> tuple[str, int, Style]:
    level = max(1, min(4, todo.urgency))
    return "!" * level, 5, Style(color=theme.URGENCY[level])


# --------------------------------------------------------------------------
# Building blocks
# --------------------------------------------------------------------------

E = TypeVar("E")


class RowList(Widget, Generic[E], can_focus=True):
    """Bordered list with a cursor that stays on the same entry when the data is reloaded."""

    cursor: reactive[int] = reactive(0)

    def __init__(self, title: str, *, empty: str = "Nothing here.", id: str | None = None, classes: str = "") -> None:
        super().__init__(id=id, classes=f"panel rows {classes}".strip())
        self.border_title = title
        self.empty = empty
        self.entries: list[E] = []
        self._top = 0
        self._owner: list[int | None] = []  # entry of each line on screen

    @property
    def todo_app(self) -> "TodoApp":
        return self.app  # type: ignore[return-value]

    @property
    def current(self) -> E | None:
        return self.entries[self.cursor] if 0 <= self.cursor < len(self.entries) else None

    def key(self, entry: E) -> Any:
        return entry.id  # type: ignore[attr-defined]

    def set_entries(self, entries: list[E]) -> None:
        keep = self.key(self.current) if self.current is not None else None
        self.entries = entries
        index = next((i for i, e in enumerate(entries) if self.key(e) == keep), self.cursor)
        self.cursor = max(0, min(index, len(entries) - 1))
        self.refresh()

    # ---- rendering ---------------------------------------------------------

    def line(self, entry: E, width: int) -> Text:
        raise NotImplementedError

    def heading(self, index: int) -> Text | None:
        """Line shown above entry `index`, e.g. the day it belongs to."""
        return None

    def footer(self, shown: int) -> Text | None:
        """Last line; `shown` = entries on screen."""
        return None

    def _lines(self, width: int) -> tuple[list[Text], list[int | None]]:
        """Every line and the entry it belongs to (None = heading)."""
        lines: list[Text] = []
        owner: list[int | None] = []
        for i, entry in enumerate(self.entries):
            heading = self.heading(i)
            if heading is not None:
                lines.append(heading)
                owner.append(None)
            selected = i == self.cursor and self.has_focus
            text = Text().append("▌" if selected else " ", style=Style(color=theme.ACCENT))
            text.append_text(self.line(entry, width - 1))
            if selected:
                text.pad_right(width - text.cell_len)
                text.stylize(Style(bgcolor=theme.CURSOR_BG))
            lines.append(text)
            owner.append(i)
        return lines, owner

    def render(self) -> Text:
        width, height = self.content_size
        if not self.entries:
            return Text.from_markup(self.empty, style=MUTED)
        header = self.header_line(width)
        head = [] if header is None else [header]
        has_footer = self.footer(0) is not None
        room = max(1, height - len(head) - has_footer)
        lines, owner = self._lines(width)
        at = owner.index(self.cursor)
        first = at - 1 if at and owner[at - 1] is None else at  # keep the heading of the row in view
        self._top = max(0, min(self._top, first, len(lines) - 1))
        if at >= self._top + room:
            self._top = at - room + 1
        self._top = max(0, min(self._top, len(lines) - room))
        shown = lines[self._top : self._top + room]
        self._owner = [None] * len(head) + owner[self._top : self._top + room]
        out = [*head, *shown]
        foot = self.footer(sum(o is not None for o in owner[self._top : self._top + room]))
        if foot is not None:
            out.append(foot)
        for text in out:
            text.truncate(width, overflow="ellipsis")
        return Text("\n").join(out)

    def header_line(self, width: int) -> Text | None:
        return None

    def on_click(self, event: events.Click) -> None:
        self.focus()
        offset = event.get_content_offset(self)
        if offset is not None and self.entries and offset.y < len(self._owner):
            index = self._owner[offset.y]
            if index is not None:
                self.cursor = index

    def on_focus(self) -> None:
        self.refresh()

    def on_blur(self) -> None:
        self.refresh()

    # ---- navigation --------------------------------------------------------

    def action_cursor_down(self) -> None:
        self.cursor = max(0, min(self.cursor + 1, len(self.entries) - 1))

    def action_cursor_up(self) -> None:
        self.cursor = max(0, self.cursor - 1)

    def action_first(self) -> None:
        self.cursor = 0

    def action_last(self) -> None:
        self.cursor = max(0, len(self.entries) - 1)


class TodoRows(RowList[Todo]):
    """Todo rows with due, urgency and effort; `space` completes, `enter` opens the list view."""

    BINDINGS = bindings("rows", "items")

    def line(self, entry: Todo, width: int) -> Text:
        left = self.check(entry).append(entry.label)
        if entry.recurrence:
            left.append(f" ↻ {entry.recurrence}", style=Style(color=theme.TEAL))
        return columns(left, [due_cell(entry, date.today()), urgency_cell(entry), (format_effort(entry.effort), 6, Style())], width)

    def check(self, todo: Todo) -> Text:
        if self.todo_app.done_today(todo) is None:
            return Text("○  ")
        return Text().append("✓  ", style=Style(color=theme.GREEN))

    async def action_toggle_done(self) -> None:
        todo = self.current
        if todo is None:
            return
        if await self.todo_app.toggle_todo(todo):
            self.todo_app.todo_changed()

    async def _update(self, **fields: Any) -> None:
        todo = self.current
        if todo is not None and await self.todo_app.call(self.todo_app.api.update_todo(todo.id, **fields)) is not None:
            self.todo_app.todo_changed()

    async def action_urgency(self, delta: int) -> None:
        todo = self.current
        if todo is not None and 1 <= todo.urgency + delta <= 4:
            await self._update(urgency=todo.urgency + delta)

    async def action_open(self) -> None:
        if self.current is not None:
            await self.todo_app.open_todo(self.current)


class Stat(Vertical):
    """Bordered number with a caption. `digits` draws it three rows tall."""

    def __init__(self, title: str, *, color: str = theme.TEXT, digits: bool = False, id: str) -> None:
        super().__init__(id=id, classes="panel stat")
        self.border_title = title
        self._value = (Digits if digits else Static)("–", classes="stat-value")
        self._value.styles.color = color
        self._caption = Static("", classes="stat-caption")

    def compose(self) -> ComposeResult:
        yield self._value
        yield self._caption

    def show(self, value: str, caption: str) -> None:
        self._value.update(value)
        self._caption.update(caption)


class DataView(Container):
    """A view that loads its own data whenever it is shown or a todo changed."""

    @property
    def todo_app(self) -> "TodoApp":
        return self.app  # type: ignore[return-value]

    def refresh_data(self) -> None:
        self.run_worker(self.load(), group="view-load", exclusive=True)

    async def load(self) -> None:
        raise NotImplementedError

    def set_info(self, *parts: str) -> None:
        from .statusbar import SEP

        self.todo_app.statusbar.update_state(view_info=SEP.join(parts))


# --------------------------------------------------------------------------
# Matrix
# --------------------------------------------------------------------------


class Quadrant(TodoRows):
    BINDINGS = bindings("matrix")

    def __init__(self, title: str, hint: str, **kwargs: Any) -> None:
        super().__init__(title, **kwargs)
        self.title_text = title
        self.border_subtitle = hint

    def set_entries(self, entries: list[Todo]) -> None:
        super().set_entries(entries)
        self.border_title = f"{self.title_text} · {len(entries)}"

    async def action_important(self) -> None:
        if self.current is not None:
            await self._update(important=not self.current.important)


class MatrixView(DataView):
    """Columns urgent / not urgent, rows important / not important, for the open workspace."""

    def compose(self) -> ComposeResult:
        yield Quadrant("Do now", "important · urgent", id="matrix-do")
        yield Quadrant("Schedule", "important · not urgent", id="matrix-schedule")
        yield Quadrant("Quick wins", "not important · urgent", id="matrix-quick")
        yield Quadrant("Drop", "not important · not urgent", id="matrix-drop")

    async def load(self) -> None:
        app = self.todo_app
        workspace = app.todos.workspace
        if workspace is None:
            self.set_info("no workspace")
            todos: list[Todo] = []
        else:
            path = app.workspaces.path_of(workspace.id)
            self.set_info(path)
            result = await app.call(app.api.list_todos(workspace.id, "due"))
            if result is None:
                return
            todos = [t for t in result if not t.done]
            await app.load_done_today()
            self.set_info(path, f"{len(todos)} open")
        today = date.today()
        # The API sorts among siblings only; a box mixes levels.
        todos.sort(key=lambda t: (t.due is None, t.due or today, -t.urgency))
        for box in self.query(Quadrant):
            box.set_entries([t for t in todos if box.id == f"matrix-{quadrant(t, today)}"])


# --------------------------------------------------------------------------
# Log
# --------------------------------------------------------------------------


class DoneLog(RowList[Completion]):
    BINDINGS = bindings("rows", "log")

    def __init__(self, **kwargs: Any) -> None:
        super().__init__("Done log", empty="Nothing finished in this period.", **kwargs)
        self.names: dict[int, str] = {}
        self.next_cursor: str | None = None

    def heading(self, index: int) -> Text | None:
        day = self.entries[index].at.date()
        if index and self.entries[index - 1].at.date() == day:
            return None
        ago = (date.today() - day).days
        name = {0: "Today · ", 1: "Yesterday · "}.get(ago, "")
        return Text(f"{name}{day:%a} {day.day} {day:%b}", style=Style(color=theme.MUTED, bold=True))

    def line(self, entry: Completion, width: int) -> Text:
        left = Text().append("✓  ", style=Style(color=theme.GREEN)).append(entry.label)
        if entry.recurrence:
            left.append(f" ↻ {entry.recurrence}", style=Style(color=theme.TEAL))
        if entry.parent_label:
            left.append(f" in {entry.parent_label}", style=DIM)
        late = (entry.at.date() - entry.due).days if entry.due and not entry.on_time else 0
        status = ("on time", 9, Style(color=theme.GREEN)) if entry.on_time else (f"{late}d late", 9, Style(color=theme.ORANGE))
        name = self.names.get(entry.workspace_id, "—")
        return columns(left, [(name, 13, MUTED), (f"{entry.at:%H:%M}", 7, Style()), (format_effort(entry.effort), 6, Style()), status], width)

    def footer(self, shown: int) -> Text | None:
        return Text("more below · j loads it", style=DIM) if self.next_cursor else None

    @property
    def view(self) -> "LogView":
        return next(a for a in self.ancestors if isinstance(a, LogView))

    async def action_cursor_down(self) -> None:
        if self.next_cursor and self.cursor == len(self.entries) - 1:
            await self.view.load_more()
        super().action_cursor_down()

    async def action_reopen(self) -> None:
        entry = self.current
        if entry is None:
            return
        app = self.todo_app
        todo = await app.call(app.api.reopen(entry.id))
        if todo is not None:
            app.notify(f"↺ {todo.label} reopened" + (f" · due {format_due(todo.due)}" if todo.due else ""), timeout=4)
            app.todo_changed()

    def action_cycle_range(self) -> None:
        self.view.cycle_range()

    def action_toggle_scope(self) -> None:
        self.view.toggle_scope()


class LogView(DataView):
    RANGES = (("last 7 days", 7), ("last 30 days", 30), ("all time", None))

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.range_index = 0
        self.one_workspace = False

    def compose(self) -> ComposeResult:
        with Horizontal(classes="stats"):
            yield Stat("Done", color=theme.GREEN, id="log-done")
            yield Stat("On time", id="log-on-time")
            yield Stat("Effort logged", id="log-effort")
            yield Stat("Streak", color=theme.TEAL, id="log-streak")
        with Horizontal(classes="columns"):
            yield DoneLog(id="log-entries")
            activity = Static("", classes="panel side", id="log-activity")
            activity.border_title = f"Last {HEATMAP_WEEKS} weeks"
            yield activity

    @property
    def scope(self) -> int | None:
        workspace = self.todo_app.todos.workspace
        return workspace.id if self.one_workspace and workspace else None

    @property
    def start(self) -> date:
        days = self.RANGES[self.range_index][1]
        return ALL_TIME if days is None else date.today() - timedelta(days=days - 1)

    def cycle_range(self) -> None:
        self.range_index = (self.range_index + 1) % len(self.RANGES)
        self.refresh_data()

    def toggle_scope(self) -> None:
        self.one_workspace = not self.one_workspace and self.todo_app.todos.workspace is not None
        self.refresh_data()

    async def load(self) -> None:
        app, scope, start, today = self.todo_app, self.scope, self.start, date.today()
        label = self.RANGES[self.range_index][0]
        self.set_info(app.workspaces.path_of(scope) if scope else "all workspaces", label)
        result = await app.call(
            asyncio.gather(
                app.api.report_summary(start, today, scope),
                app.api.list_completions(start, today, scope),
                app.api.completed_per_day(heatmap_start(today), today, scope),
                app.api.report_workspaces(start, today, scope),
            )
        )
        if result is None:
            return
        summary, (entries, cursor), days, per_workspace = result
        done = summary["completed"]
        self.query_one("#log-done", Stat).show(str(done), label)
        self.query_one("#log-on-time", Stat).show(f"{summary['completed_on_time']} / {done}", label)
        self.query_one("#log-effort", Stat).show(format_effort(summary["effort_completed_minutes"]), label)
        self.query_one("#log-streak", Stat).show(plural(summary["current_streak_days"], "day"), "current")
        log = self.query_one(DoneLog)
        log.names = {w.id: w.label for w in app.workspaces.items}
        log.next_cursor = cursor
        log.set_entries(entries)
        self.query_one("#log-activity", Static).update(self._activity(days, per_workspace, label))

    async def load_more(self) -> None:
        log, app = self.query_one(DoneLog), self.todo_app
        cursor = log.next_cursor
        result = await app.call(app.api.list_completions(self.start, None, self.scope, cursor=cursor))
        if result is not None and log.next_cursor == cursor:
            log.next_cursor = result[1]
            log.set_entries(log.entries + result[0])

    @staticmethod
    def _activity(days: list[tuple[date, int]], per_workspace: list[dict[str, Any]], label: str) -> Text:
        months = [" "] * (HEATMAP_WEEKS + 2)
        for week in range(HEATMAP_WEEKS):
            first = next((d for d, _ in days[week * 7 : week * 7 + 7] if d.day <= 7 and d.weekday() == 0), None)
            if first:
                at = min(week, HEATMAP_WEEKS - 3)  # keep the last name whole
                months[at : at + 3] = f"{first:%b}"
        out = Text("    " + "".join(months[:HEATMAP_WEEKS]) + "\n", style=MUTED)
        for weekday, name in enumerate(("Mon", "", "Wed", "", "Fri", "", "")):
            out.append(f"{name:<4}", style=MUTED)
            for day, count in days[weekday::7]:
                out.append("■", style=Style(color=HEAT[heat_level(count)], underline=day == date.today()))
            out.append("\n")
        out.append(f"\n{label}\n", style=Style(color=theme.MUTED, bold=True))
        rows = sorted((r for r in per_workspace if r["completed"]), key=lambda r: -r["completed"])
        for row in rows:
            size = max(1, round(row["completed"] / rows[0]["completed"] * 11))
            name = Text(row["label"], style=MUTED)
            name.truncate(13, overflow="ellipsis", pad=True)
            out.append_text(name).append(" " + "█" * size, style=Style(color=theme.GREEN)).append(f" {row['completed']}\n")
        if not rows:
            out.append("nothing done", style=DIM)
        return out


# --------------------------------------------------------------------------
# Summary
# --------------------------------------------------------------------------


class FocusRow(TodoRows):
    """The single most pressing todo."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__("Focus", empty="Nothing left to do.", **kwargs)

    def line(self, entry: Todo, width: int) -> Text:
        right = Text()
        days = (date.today() - entry.due).days if entry.due else 0
        if days > 0:
            right.append(f"⚠ {plural(days, 'day')} overdue  ", style=Style(color=theme.RED))
        elif entry.due:
            right.append("due today  " if days == 0 else f"{format_due(entry.due)}  ")
        right.append(urgency_cell(entry)[0], style=urgency_cell(entry)[2])
        if entry.effort:
            right.append(f"  {format_effort(entry.effort)}")
        left = self.check(entry).append(entry.label)
        left.truncate(max(8, width - right.cell_len - 2), overflow="ellipsis")
        left.pad_right(width - right.cell_len - left.cell_len)
        return left.append_text(right)


class NextUp(TodoRows):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__("Next up", empty="Nothing left to do.", **kwargs)

    def header_line(self, width: int) -> Text | None:
        return columns(Text().append(" todo", style=DIM), [("due", 10, DIM), ("urg", 5, DIM), ("eff", 6, DIM)], width)

    def footer(self, shown: int) -> Text | None:
        parts = [f"{len(self.entries)} open"]
        if len(self.entries) > shown:
            parts.insert(0, f"+{len(self.entries) - shown} more")
        if effort := total_effort(self.entries):
            parts.append(f"~{format_effort(effort)} est.")
        return Text(" " + " · ".join(parts), style=DIM)


class SummaryView(DataView):
    def compose(self) -> ComposeResult:
        yield FocusRow(id="summary-focus")
        with Horizontal(classes="stats"):
            yield Stat("Overdue", color=theme.RED, digits=True, id="summary-overdue")
            yield Stat("Due today", digits=True, id="summary-today")
            yield Stat("Next 3 days", color=theme.YELLOW, digits=True, id="summary-soon")
            yield Stat("Done today", color=theme.GREEN, digits=True, id="summary-done")
        with Horizontal(classes="columns"):
            yield NextUp(id="summary-next")
            week = Static("", classes="panel side", id="summary-week")
            week.border_title = "Last 7 days"
            yield week

    async def load(self) -> None:
        app, today = self.todo_app, date.today()
        start = today - timedelta(days=6)
        self.set_info("all workspaces")
        result = await app.call(
            asyncio.gather(app.api.list_open_todos(), app.api.completed_per_day(start, today), app.api.report_summary(start, today))
        )
        if result is None:
            return
        todos, days, week = result
        await app.load_done_today()
        self.set_info("all workspaces", f"{len(todos)} open")

        overdue = [t for t in todos if is_overdue(t.due, today=today)]
        due_today = [t for t in todos if t.due == today]
        soon_end = today + timedelta(days=3)
        soon = [t for t in todos if t.due and today < t.due <= soon_end]
        focus = self.query_one(FocusRow)
        focus.set_class(not overdue, "-calm")
        focus.set_entries(todos[:1])
        self.query_one(NextUp).set_entries(todos)
        self.query_one("#summary-overdue", Stat).show(
            str(len(overdue)), f"since {format_due(overdue[0].due, today)}" if overdue else "all caught up"
        )
        self.query_one("#summary-today", Stat).show(str(len(due_today)), "still open" if due_today else "nothing left")
        self.query_one("#summary-soon", Stat).show(str(len(soon)), f"due by {format_due(soon_end, today)}")
        self.query_one("#summary-done", Stat).show(str(days[-1][1]), f"streak {plural(week['current_streak_days'], 'day')}")
        self.query_one("#summary-week", Static).update(self._week(days, week))

    @staticmethod
    def _week(days: list[tuple[date, int]], week: dict[str, Any]) -> Text:
        out = Text()
        room = 22
        peak = max(n for _, n in days)
        for day, count in days:
            is_today = day == date.today()
            out.append(f"{day:%a}  ", style=Style(color=theme.ACCENT, bold=True) if is_today else MUTED)
            size = count * 2 if peak * 2 <= room else max(bool(count), round(count / peak * room))
            bar = Text("█" * size or "·", style=Style(color=theme.GREEN if count else theme.BORDER))
            bar.pad_right(room - bar.cell_len)
            out.append_text(bar).append(f"{count:>3}\n")
        parts = [f"{week['completed']} done"]
        if week["effort_completed_minutes"]:
            parts.append(format_effort(week["effort_completed_minutes"]))
        if week["completed"]:
            parts.append(f"{week['completed_on_time']}/{week['completed']} on time")
        return out.append(" · ".join(parts), style=DIM)
