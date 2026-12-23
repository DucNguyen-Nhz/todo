"""Modal screens: help overlay and delete confirmation."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Grid, Vertical
from textual.screen import ModalScreen
from textual.widgets import Static

from . import theme
from .keys import help_rows


class HelpScreen(ModalScreen[None]):
    BINDINGS = [
        Binding("escape,question_mark,q", "dismiss", "Close", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Grid(id="help-box") as box:
            box.border_title = "Keys"
            box.border_subtitle = "esc to close"
            for key, desc in help_rows():
                yield Static(f"[b {theme.ACCENT}]{key:<8}[/] {desc}", classes="help-row")

    def on_click(self) -> None:
        self.dismiss()


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS = [
        Binding("y", "answer(True)", "Yes", show=False),
        Binding("n,escape", "answer(False)", "No", show=False),
    ]

    def __init__(self, message: str) -> None:
        super().__init__()
        self.message = message

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm-box"):
            yield Static(self.message, id="confirm-message")
            yield Static(f"[b {theme.RED}]\\[y] yes[/]   [{theme.MUTED}]\\[n] no[/]", id="confirm-buttons")

    def action_answer(self, value: bool) -> None:
        self.dismiss(value)
