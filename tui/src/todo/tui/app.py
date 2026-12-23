"""TodoApp: dooit-style TUI over the REST API. Views: list (workspaces | todos), matrix, log, summary."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Awaitable, TypeVar

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import ContentSwitcher, Input, Static

from ..api.client import ApiClient, ApiError
from ..api.models import Todo, Workspace
from ..utils.dates import format_due
from .editor import InlineEditor
from .keys import bindings
from .screens import HelpScreen
from .statusbar import SearchInput, StatusBar
from .todos import SORT_ARROWS, SORTS, TodoHeader, TodoList
from .tree import TreeList, ancestors
from .views import VIEWS, DataView, LogView, MatrixView, SummaryView, tabs_markup
from .workspaces import WorkspaceList

R = TypeVar("R")


class TodoApp(App):
    CSS_PATH = "app.tcss"
    TITLE = "todo"
    BINDINGS = bindings("global")
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, api: ApiClient, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.api = api
        self.mode = "normal"
        self.view = "list"
        self._list_stale = False  # a todo changed in another view
        self._done_today: dict[int, int] = {}  # recurring todo id -> completion event id
        self._list_focus: TreeList | None = None  # pane to focus when returning to the list view
        self._search_target: TreeList | None = None

    # ---- layout ------------------------------------------------------------

    def compose(self) -> ComposeResult:
        with Horizontal(id="header"):
            yield Static("todo", id="app-name")
            yield Static(tabs_markup(self.view), id="view-tabs")
            yield Static("", id="clock")
        with ContentSwitcher(initial="view-list", id="views"):
            with Horizontal(id="view-list"):
                with Vertical(id="ws-panel", classes="panel"):
                    yield WorkspaceList(id="workspaces")
                    yield InlineEditor(id="ws-editor")
                with Vertical(id="todo-panel", classes="panel"):
                    yield TodoHeader(id="todo-header")
                    yield TodoList(id="todos")
                    yield InlineEditor(id="todo-editor")
            yield MatrixView(id="view-matrix")
            yield LogView(id="view-log")
            yield SummaryView(id="view-summary")
        yield StatusBar(id="status")

    @property
    def workspaces(self) -> WorkspaceList:
        return self.query_one(WorkspaceList)

    @property
    def todos(self) -> TodoList:
        return self.query_one(TodoList)

    @property
    def statusbar(self) -> StatusBar:
        return self.query_one(StatusBar)

    async def on_mount(self) -> None:
        self.query_one("#ws-panel").border_title = "Workspaces"
        self._tick()
        self.set_interval(1, self._tick)
        self.workspaces.focus()
        self.refresh_status()
        await self.workspaces.reload()
        if self.workspaces.rows:
            await self.open_workspace(self.workspaces.rows[0].item)

    async def on_unmount(self) -> None:
        await self.api.aclose()

    def _tick(self) -> None:
        now = datetime.now()
        self.query_one("#clock", Static).update(now.strftime("%a %d %b %Y · %H:%M"))

    # ---- API helper --------------------------------------------------------

    async def call(self, awaitable: Awaitable[R]) -> R | None:
        """Await an API call; on failure show an error toast and return None. Never raises."""
        try:
            return await awaitable
        except ApiError as e:
            if e.status == 0:
                self.notify(f"{self.api.host} · ctrl+r to retry", title=f"✗ {e.message.split(':')[0]}", severity="error", timeout=5)
            else:
                self.notify(e.message, title=f"✗ {e.code}", severity="error", timeout=5)
        except (KeyError, TypeError, ValueError) as e:
            self.notify(f"{type(e).__name__}: {e}", title="✗ bad API response", severity="error", timeout=5)
        return None

    # ---- state -------------------------------------------------------------

    def set_mode(self, mode: str, detail: str = "") -> None:
        self.mode = mode
        self.statusbar.update_state(mode=mode, detail=detail)

    def refresh_status(self) -> None:
        todos = self.todos
        done, total = todos.stats()
        path = self.workspaces.path_of(todos.workspace.id) if todos.workspace else ""
        panel = self.query_one("#todo-panel")
        panel.border_title = path or "Todos"
        panel.border_subtitle = f"sort: {todos.sort}{SORT_ARROWS[todos.sort]}"
        self.statusbar.update_state(
            path=path, done=done, total=total, filter_text=todos.filter_text
        )

    def workspaces_changed(self) -> None:
        todos = self.todos
        if todos.workspace is not None:
            ws = self.workspaces.item_by_id(todos.workspace.id)
            if ws is None:
                self.call_later(self.open_workspace, None)
                return
            todos.workspace = ws
        self.refresh_status()

    async def open_workspace(self, workspace: Workspace | None) -> None:
        self.workspaces.opened_id = workspace.id if workspace else None
        self.workspaces.refresh()
        await self.todos.set_workspace(workspace)
        self.refresh_status()

    # ---- messages ----------------------------------------------------------

    async def on_workspace_list_opened(self, message: WorkspaceList.Opened) -> None:
        await self.open_workspace(message.workspace)
        self.todos.focus()

    async def on_workspace_list_removed(self, _message: WorkspaceList.Removed) -> None:
        await self.open_workspace(None)

    async def on_input_changed(self, event: Input.Changed) -> None:
        if isinstance(event.input, SearchInput) and self.mode == "search" and self._search_target:
            await self._search_target.set_filter(event.value)
            self.statusbar.update_state(matches=self._search_target.match_count())
            self.refresh_status()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if isinstance(event.input, SearchInput):
            event.stop()
            self._end_search()

    async def on_search_input_cancelled(self, _message: SearchInput.Cancelled) -> None:
        target = self._search_target
        if target is not None:
            await target.set_filter("")
        self._end_search()
        self.refresh_status()

    def _end_search(self) -> None:
        target = self._search_target or self.todos
        self._search_target = None
        self.set_mode("normal")
        target.focus()

    # ---- global actions ----------------------------------------------------

    def _focused_tree(self) -> TreeList:
        focused = self.focused
        return focused if isinstance(focused, TreeList) else self.todos

    @property
    def _list_ready(self) -> bool:
        """List-pane actions only apply in NORMAL mode while the list view is showing."""
        return self.mode == "normal" and self.view == "list"

    def action_show_view(self, view: str) -> None:
        if self.mode != "normal" or view not in VIEWS or view == self.view:
            return
        if self.view == "list":
            self._list_focus = self._focused_tree()
        self.view = view
        switcher = self.query_one("#views", ContentSwitcher)
        switcher.current = f"view-{view}"
        self.query_one("#view-tabs", Static).update(tabs_markup(view))
        self.statusbar.update_state(view=view)
        if view == "list":
            (self._list_focus or self.todos).focus()
            if self._list_stale:
                self._list_stale = False
                self.run_worker(self.todos.reload(), group="list-reload", exclusive=True)
        else:
            data_view = switcher.query_one(f"#view-{view}", DataView)
            next(w for w in data_view.query("*") if w.can_focus).focus()
            data_view.refresh_data()

    async def load_done_today(self) -> None:
        """Remember which recurring todos were completed today."""
        result = await self.call(self.api.list_completions(date.today()))
        if result is not None:
            # Newest first, so the latest completion of a todo wins.
            self._done_today = {e.todo_id: e.id for e in reversed(result[0]) if e.recurring}

    def done_today(self, todo: Todo) -> int | None:
        """Event id of today's completion of a recurring todo, while its next date is still ahead.

        The todo itself is open again, so without this it would look untouched, and a second
        `space` would complete the next date too.
        """
        if not todo.recurrence or todo.done or (todo.due is not None and todo.due <= date.today()):
            return None
        return self._done_today.get(todo.id)

    async def toggle_todo(self, todo: Todo) -> bool:
        """Complete or reopen `todo`; returns whether it changed."""
        event_id = self.done_today(todo)
        if event_id is not None:
            updated = await self.call(self.api.reopen(event_id))
            if updated is not None:
                self.notify(f"↺ {updated.label} · due {format_due(updated.due)}", timeout=4)
        else:
            updated = await self.call(self.api.toggle_todo(todo.id))
            if updated is not None and todo.recurrence and not todo.done:
                self.notify(f"✓ {updated.label} done for today · next {format_due(updated.due)}", timeout=4)
        if updated is None:
            return False
        if todo.recurrence:
            todo.due = updated.due
            await self.load_done_today()
        return True

    def todo_changed(self) -> None:
        """A todo was changed outside the list view."""
        self._list_stale = True
        if self.view != "list":
            self.query_one(f"#view-{self.view}", DataView).refresh_data()

    async def open_todo(self, todo: Todo) -> None:
        """Show `todo` in the list view."""
        workspace = self.workspaces.item_by_id(todo.workspace_id)
        if workspace is None:
            return
        self._list_stale = False
        self.action_show_view("list")
        await self.open_workspace(workspace)
        for parent in ancestors(self.todos.items, todo.id):
            self.todos.collapsed.discard(parent.id)
        self.todos.rebuild(keep_id=todo.id)
        self.workspaces.select_id(workspace.id)
        self.todos.focus()

    def action_switch_pane(self) -> None:
        if not self._list_ready:
            return
        if self.workspaces.has_focus:
            self.todos.focus()
        else:
            self.workspaces.focus()

    def action_help(self) -> None:
        if self.mode == "normal":
            self.push_screen(HelpScreen())

    async def action_reload(self) -> None:
        if self.mode != "normal":
            return
        await self.workspaces.reload()
        if self.view != "list":
            self._list_stale = True
            self.query_one(f"#view-{self.view}", DataView).refresh_data()
            return
        await self.todos.reload()

    async def action_cycle_sort(self) -> None:
        if not self._list_ready:
            return
        todos = self.todos
        todos.sort = SORTS[(SORTS.index(todos.sort) + 1) % len(SORTS)]
        await todos.reload()
        self.refresh_status()

    def action_search(self) -> None:
        if not self._list_ready:
            return
        target = self._focused_tree()
        self._search_target = target
        search = self.query_one(SearchInput)
        self.set_mode("search")
        self.statusbar.update_state(matches=target.match_count() if target.filter_text else 0)
        with search.prevent(Input.Changed):
            search.value = target.filter_text
        search.cursor_position = len(search.value)
        search.focus()
