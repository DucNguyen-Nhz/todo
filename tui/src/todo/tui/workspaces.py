"""Workspace pane: tree of workspaces; `l`/`enter` opens one in the todo pane."""

from __future__ import annotations

from rich.style import Style
from rich.text import Text
from textual.message import Message

from ..api.models import Workspace
from . import theme
from .keys import bindings
from .tree import Row, TreeList, ancestors, filter_with_ancestors, highlight_matches, label_matches


class WorkspaceList(TreeList[Workspace]):
    BINDINGS = bindings("global", "rows", "tree", "workspaces")

    class Opened(Message):
        def __init__(self, workspace: Workspace) -> None:
            super().__init__()
            self.workspace = workspace

    class Removed(Message):
        """The opened workspace (or an ancestor of it) was deleted."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.opened_id: int | None = None
        self.empty_text = f"No workspaces. Press [b {theme.ACCENT}]a[/]."

    # ---- data --------------------------------------------------------------

    def filtered_items(self) -> list[Workspace]:
        if not self.filter_text:
            return self.items
        return filter_with_ancestors(self.items, lambda w: label_matches(w.label, self.filter_text))

    def match_count(self) -> int:
        return sum(label_matches(w.label, self.filter_text) for w in self.items)

    async def set_filter(self, text: str) -> None:
        self.filter_text = text
        self.rebuild()

    async def reload(self, keep_id: int | None = None) -> None:
        result = await self.todo_app.call(self.todo_app.api.list_workspaces())
        if result is None:
            return
        self.set_items(sorted(result, key=lambda w: w.position), keep_id)
        self.todo_app.workspaces_changed()

    def path_of(self, workspace_id: int) -> str:
        ws = self.item_by_id(workspace_id)
        if ws is None:
            return ""
        return " / ".join([a.label for a in ancestors(self.items, workspace_id)] + [ws.label])

    # ---- rendering ---------------------------------------------------------

    def render_row(self, row: Row[Workspace], width: int, is_cursor: bool) -> Text:
        ws = row.item
        opened = ws.id == self.opened_id
        t = Text()
        t.append_text(self.gutter(is_cursor))
        t.append("  " * row.depth + self.fold_marker(row), style=Style(color=theme.MUTED))
        start = len(t.plain)
        t.append(ws.label, style=Style(bold=opened, color=theme.TEXT))
        highlight_matches(t, start, ws.label, self.filter_text)
        if opened:
            t.truncate(width - 2, overflow="ellipsis", pad=True)
            t.append("◂", style=Style(color=theme.ACCENT))
        return t

    # ---- actions -----------------------------------------------------------

    def action_open(self) -> None:
        row = self.cursor_row
        if row is None or row.item.id == self.DRAFT_ID:
            return
        if row.has_children and not row.expanded:
            self.collapsed.discard(row.item.id)
            self.rebuild()
        self.post_message(self.Opened(row.item))

    def make_draft(self, parent_id: int | None) -> Workspace:
        return Workspace(id=self.DRAFT_ID, label="", parent_id=parent_id, position=10**9)

    async def api_create(self, label: str, parent_id: int | None) -> Workspace:
        return await self.todo_app.api.create_workspace(label, parent_id)

    async def api_move(self, item_id: int, parent_id: int | None, position: int) -> Workspace:
        return await self.todo_app.api.move_workspace(item_id, parent_id, position)

    async def api_delete(self, item_id: int) -> None:
        await self.todo_app.api.delete_workspace(item_id)

    async def api_rename(self, item_id: int, label: str) -> Workspace:
        return await self.todo_app.api.update_workspace(item_id, label=label)

    def describe_delete(self, item: Workspace, count: int) -> str:
        extra = f" and {count} sub-workspace{'s' if count != 1 else ''}" if count else ""
        return f'Delete workspace [b]"{item.label}"[/b]{extra}?\n[{theme.MUTED}]All their todos are deleted too.[/]'

    def after_delete(self, item: Workspace) -> None:
        if self.opened_id is not None and self.item_by_id(self.opened_id) is None:
            self.opened_id = None
            self.post_message(self.Removed())
