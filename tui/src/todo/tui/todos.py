"""Todo pane: tree of todos of the opened workspace, with due/urgency/effort/recurrence columns."""

from __future__ import annotations

from datetime import date
from typing import Any

from rich.style import Style
from rich.text import Text
from textual.widget import Widget

from ..api.models import Todo, Workspace
from ..utils.dates import (
    format_due,
    format_effort,
    is_overdue,
    local_midnight,
    parse_due,
    parse_effort,
    parse_recurrence,
)
from . import theme
from .keys import bindings
from .tree import Row, TreeList, highlight_matches, label_matches

SORTS = ("position", "due", "urgency", "label", "created")
SORT_ARROWS = {"position": "", "due": " ↑", "urgency": " ↓", "label": " ↑", "created": " ↑"}

# Right-hand column widths (cells): due, urgency, effort, recurrence.
COLS = (("due", 10), ("urg", 7), ("eff", 7), ("recur", 7))
RIGHT_W = sum(w for _, w in COLS)


def label_width(width: int) -> int:
    """Width of the gutter+label column for a row of `width` cells."""
    return max(12, width - RIGHT_W)


def column_x(width: int, field: str) -> tuple[int, int]:
    x = label_width(width)
    for name, w in COLS:
        if name == field:
            return x, w
        x += w
    raise KeyError(field)


def _cell(text: str, width: int, style: Style | None = None) -> Text:
    t = Text(text, style=style or Style())
    t.truncate(width - 1, overflow="ellipsis")
    t.pad_right(width - t.cell_len)
    return t


class TodoHeader(Widget):
    """Column header line above the todo list."""

    def render(self) -> Text:
        width = self.size.width
        dim = Style(color=theme.DIM)
        t = _cell(" todo", label_width(width), dim)
        for name, w in COLS:
            t.append_text(_cell(name, w, dim))
        return t


class TodoList(TreeList[Todo]):
    BINDINGS = bindings("global", "rows", "tree", "todos")

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.workspace: Workspace | None = None
        self.sort: str = "position"
        self.search_items: list[Todo] = []
        self._update_empty_text()

    def _update_empty_text(self) -> None:
        if self.workspace is None:
            self.empty_text = f"Open a workspace with [b {theme.ACCENT}]l[/] / [b {theme.ACCENT}]enter[/]."
        elif self.filter_text:
            self.empty_text = f"No todos match [b {theme.YELLOW}]{self.filter_text}[/]."
        else:
            self.empty_text = f"No todos yet. Press [b {theme.ACCENT}]a[/] to add one."

    # ---- data --------------------------------------------------------------

    def filtered_items(self) -> list[Todo]:
        return self.search_items if self.filter_text else self.items

    def match_count(self) -> int:
        return sum(label_matches(t.label, self.filter_text) for t in self.search_items)

    async def set_workspace(self, workspace: Workspace | None) -> None:
        changed = workspace is None or self.workspace is None or workspace.id != self.workspace.id
        self.workspace = workspace
        if changed:
            self.collapsed.clear()
            self.filter_text = ""
            self.search_items = []
            self.items = []
            self.cursor = 0
            self.rows = []
        await self.reload()

    async def set_filter(self, text: str) -> None:
        self.filter_text = text
        await self.reload()

    async def reload(self, keep_id: int | None = None) -> None:
        self._update_empty_text()
        app = self.todo_app
        if self.workspace is None:
            self.search_items = []
            self.set_items([], keep_id)
            app.refresh_status()
            return
        ws_id = self.workspace.id
        full = await app.call(app.api.list_todos(ws_id, self.sort, done_since=local_midnight()))
        if full is None:
            app.refresh_status()
            return
        await app.load_done_today()
        if self.filter_text:
            found = await app.call(app.api.list_todos(ws_id, self.sort, self.filter_text, local_midnight()))
            self.search_items = found or []
        if self.workspace is None or self.workspace.id != ws_id:
            return  # workspace switched meanwhile
        self.set_items(full, keep_id)
        app.refresh_status()

    def stats(self) -> tuple[int, int]:
        return sum(t.done for t in self.items), len(self.items)

    # ---- rendering ---------------------------------------------------------

    def render_row(self, row: Row[Todo], width: int, is_cursor: bool) -> Text:
        todo = row.item
        today = date.today()
        done = todo.done
        dim = Style(color=theme.DIM)
        text_style = dim if done else Style(color=theme.TEXT)

        t = Text()
        t.append_text(self.gutter(is_cursor))
        t.append("  " * row.depth + self.fold_marker(row), style=Style(color=theme.MUTED))
        if done or self.todo_app.done_today(todo) is not None:
            t.append("✓", style=Style(color=theme.GREEN))
        else:
            t.append("○", style=text_style)
        t.append("  ")
        start = len(t.plain)
        t.append(todo.label, style=text_style + Style(strike=done))
        highlight_matches(t, start, todo.label, self.filter_text)
        t.truncate(label_width(width) - 1, overflow="ellipsis")
        t.pad_right(label_width(width) - t.cell_len)

        if todo.draft:
            return t

        # due
        if todo.due is None:
            t.append_text(_cell("—", COLS[0][1], dim))
        elif is_overdue(todo.due, done, today):
            t.append_text(_cell(f"⚠ {format_due(todo.due, today)}", COLS[0][1], Style(color=theme.RED)))
        else:
            t.append_text(_cell(format_due(todo.due, today), COLS[0][1], text_style))
        # urgency
        u = max(1, min(4, todo.urgency))
        t.append_text(_cell("!" * u, COLS[1][1], dim if done else Style(color=theme.URGENCY[u])))
        # effort
        t.append_text(_cell(format_effort(todo.effort), COLS[2][1], text_style))
        # recurrence
        rec = f"↻ {todo.recurrence}" if todo.recurrence else ""
        t.append_text(_cell(rec, COLS[3][1], dim if done else Style(color=theme.TEAL)))
        return t

    # ---- editing -----------------------------------------------------------

    def label_column(self, row: Row[Todo]) -> tuple[int, int]:
        x = 1 + 2 * row.depth + 2 + 3
        return x, max(6, label_width(self.scrollable_content_region.width) - x - 1)

    def can_add(self) -> bool:
        if self.workspace is None:
            self.todo_app.notify("Open a workspace first", severity="warning")
            return False
        return True

    def can_reorder(self) -> bool:
        return self.sort == "position"

    def make_draft(self, parent_id: int | None) -> Todo:
        assert self.workspace is not None
        return Todo(
            id=self.DRAFT_ID,
            workspace_id=self.workspace.id,
            label="",
            parent_id=parent_id,
            position=10**9,
            draft=True,
        )

    async def api_create(self, label: str, parent_id: int | None) -> Todo:
        assert self.workspace is not None
        return await self.todo_app.api.create_todo(self.workspace.id, label, parent_id)

    async def api_move(self, item_id: int, parent_id: int | None, position: int) -> Todo:
        return await self.todo_app.api.move_todo(item_id, parent_id, position)

    async def api_delete(self, item_id: int) -> None:
        await self.todo_app.api.delete_todo(item_id)

    async def api_rename(self, item_id: int, label: str) -> Todo:
        return await self.todo_app.api.update_todo(item_id, label=label)

    def describe_delete(self, item: Todo, count: int) -> str:
        extra = f" and {count} subtask{'s' if count != 1 else ''}" if count else ""
        return f'Delete [b]"{item.label}"[/b]{extra}?'

    async def action_edit(self, field: str = "label") -> None:
        if field == "label":
            await super().action_edit("label")
            return
        if not self._guard_ready():
            return
        todo = self.cursor_item
        if todo is None:
            return
        width = self.scrollable_content_region.width
        if field == "due":
            x, w = column_x(width, "due")
            value = todo.due.isoformat() if todo.due else ""
            parse: Any = parse_due
            w = max(w, 12)
        elif field == "effort":
            x, w = column_x(width, "eff")
            value = format_effort(todo.effort)
            parse = parse_effort
        elif field == "recurrence":
            x, w = column_x(width, "recur")
            value = todo.recurrence or ""
            parse = parse_recurrence
        else:
            return
        x = min(x, max(0, width - w))

        async def save(raw: str) -> bool:
            try:
                parsed = parse(raw)
            except ValueError as e:
                self.todo_app.notify(str(e), title="✗ invalid input", severity="error")
                return False
            await self.todo_app.call(self.todo_app.api.update_todo(todo.id, **{field: parsed}))
            await self.reload(keep_id=todo.id)
            return True

        self.open_editor(field, value, x, w, save)

    async def action_toggle_done(self) -> None:
        if not self._guard_ready():
            return
        todo = self.cursor_item
        if todo is None:
            return
        if await self.todo_app.toggle_todo(todo):
            await self.reload(keep_id=todo.id)

    async def action_urgency(self, delta: int) -> None:
        if not self._guard_ready():
            return
        todo = self.cursor_item
        if todo is None:
            return
        new = max(1, min(4, todo.urgency + delta))
        if new == todo.urgency:
            return
        await self.todo_app.call(self.todo_app.api.update_todo(todo.id, urgency=new))
        await self.reload(keep_id=todo.id)
