"""Inline editor: a one-line Input laid over the edited cell (INSERT mode)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Awaitable, Callable

from textual.binding import Binding
from textual.widgets import Input

if TYPE_CHECKING:
    from .app import TodoApp
    from .tree import TreeList

SaveFn = Callable[[str], Awaitable[bool]]
CancelFn = Callable[[], None]


class InlineEditor(Input):
    """Absolute-positioned Input. `enter` saves (save fn returns False to keep editing), `esc` cancels."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel", show=False),
        Binding("tab", "noop", show=False),
        Binding("shift+tab", "noop", show=False),
    ]

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("select_on_focus", False)
        super().__init__(**kwargs)
        self.field: str = ""
        self._on_save: SaveFn | None = None
        self._on_cancel: CancelFn | None = None
        self._owner: "TreeList | None" = None
        self._saving = False

    @property
    def is_open(self) -> bool:
        return self._owner is not None

    def open(
        self,
        field: str,
        value: str,
        x: int,
        y: int,
        width: int,
        *,
        on_save: SaveFn,
        on_cancel: CancelFn | None,
        owner: "TreeList",
    ) -> None:
        self.field = field
        self._on_save = on_save
        self._on_cancel = on_cancel
        self._owner = owner
        self.styles.offset = (x, y)
        self.styles.width = max(4, width)
        self.value = value
        self.display = True
        self.cursor_position = len(value)
        self.focus()
        app: "TodoApp" = self.app  # type: ignore[assignment]
        app.set_mode("insert", f"editing: {field}")

    def _close(self) -> None:
        owner = self._owner
        self._owner = None
        self._on_save = None
        self._on_cancel = None
        self.display = False
        app: "TodoApp" = self.app  # type: ignore[assignment]
        app.set_mode("normal")
        if owner is not None:
            owner.focus()

    def action_noop(self) -> None:
        pass

    def action_cancel(self) -> None:
        cancel = self._on_cancel
        self._close()
        if cancel is not None:
            cancel()

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        if self._on_save is None or self._saving:
            return
        self._saving = True
        try:
            save = self._on_save
            owner = self._owner
            ok = await save(event.value)
            if ok and self._owner is owner:
                self._close()
        finally:
            self._saving = False
