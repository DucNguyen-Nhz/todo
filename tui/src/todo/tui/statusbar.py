"""Bottom status bar: mode badge, workspace path, done/total, key hints; search input."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.message import Message
from textual.widgets import Input, Static

from . import theme
from .keys import STATUS_HINTS, VIEW_HINTS

SEP = f" [{theme.BORDER}]│[/] "


class SearchInput(Input):
    BINDINGS = [
        Binding("escape", "clear_search", "Clear", show=False),
        Binding("tab", "noop", show=False),
    ]

    class Cancelled(Message):
        pass

    def action_noop(self) -> None:
        pass

    def action_clear_search(self) -> None:
        self.post_message(self.Cancelled())


class StatusBar(Horizontal):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.mode = "normal"
        self.detail = ""
        self.path = ""
        self.done = 0
        self.total = 0
        self.view = "list"
        self.filter_text = ""
        self.view_info = ""  # text of the non-list views
        self.matches: int | None = None

    def compose(self) -> ComposeResult:
        yield Static("NORMAL", id="mode-badge")
        yield Static("/", id="search-prefix")
        yield SearchInput(id="search-input", placeholder="", select_on_focus=False)
        yield Static("", id="status-info")
        yield Static(STATUS_HINTS, id="status-hints")

    def on_mount(self) -> None:
        self.render_bar()

    def update_state(self, **kwargs) -> None:
        for k, v in kwargs.items():
            setattr(self, k, v)
        self.render_bar()

    def render_bar(self) -> None:
        if not self.is_mounted:
            return
        badge = self.query_one("#mode-badge", Static)
        badge.update(self.mode.upper())
        badge.styles.background = theme.MODE_COLORS[self.mode]
        searching = self.mode == "search"
        self.query_one("#search-prefix").display = searching
        self.query_one("#search-input").display = searching
        info = self.query_one("#status-info", Static)
        hints = self.query_one("#status-hints", Static)
        if self.mode == "insert":
            info.update(f"{self.detail}{SEP}enter:save  esc:cancel")
            hints.update("")
        elif searching:
            n = self.matches if self.matches is not None else 0
            info.update(f"{SEP}{n} match{'es' if n != 1 else ''}{SEP}enter:keep  esc:clear")
            hints.update("")
        elif self.view != "list":
            info.update(self.view_info)
            hints.update(VIEW_HINTS[self.view])
        else:
            parts = [self.path or "no workspace", f"{self.done}/{self.total} done"]
            if self.filter_text:
                parts.append(f"[{theme.YELLOW}]/{self.filter_text}[/]")
            info.update(SEP.join(parts))
            hints.update(STATUS_HINTS)
