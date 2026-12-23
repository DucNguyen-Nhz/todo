"""Generic tree list: flat items (id/parent_id) → indented rows with folding.

The pure helpers (`build_rows`, `filter_with_ancestors`, ...) are independent of
Textual so they can be unit tested. `TreeList` is the shared Line-API widget
used by both the workspace pane and the todo pane.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Generic, Iterable, Protocol, TypeVar

from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from textual import events
from textual.geometry import Size
from textual.message import Message
from textual.reactive import reactive
from textual.scroll_view import ScrollView
from textual.strip import Strip

from . import theme

if TYPE_CHECKING:
    from .app import TodoApp
    from .editor import InlineEditor


class TreeItem(Protocol):
    id: int
    parent_id: int | None
    label: str
    position: int


T = TypeVar("T", bound=TreeItem)


@dataclass
class Row(Generic[T]):
    item: T
    depth: int
    has_children: bool
    expanded: bool


# --------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------


def _children_map(items: Iterable[T]) -> dict[int | None, list[T]]:
    items = list(items)
    ids = {i.id for i in items}
    children: dict[int | None, list[T]] = defaultdict(list)
    for it in items:
        # Orphans (parent filtered out / missing) are shown at the top level.
        parent = it.parent_id if it.parent_id in ids else None
        children[parent].append(it)
    return children


def build_rows(items: Iterable[T], collapsed: set[int] | frozenset[int] = frozenset()) -> list[Row[T]]:
    """Depth-first rows. Sibling order is the order of `items` (server order)."""
    children = _children_map(items)
    rows: list[Row[T]] = []
    seen: set[int] = set()

    def walk(parent: int | None, depth: int) -> None:
        for it in children.get(parent, []):
            if it.id in seen:  # defensive: cycles in bad data
                continue
            seen.add(it.id)
            kids = bool(children.get(it.id))
            expanded = it.id not in collapsed
            rows.append(Row(it, depth, kids, expanded))
            if kids and expanded:
                walk(it.id, depth + 1)

    walk(None, 0)
    return rows


def children_of(items: Iterable[T], parent_id: int | None) -> list[T]:
    return [i for i in items if i.parent_id == parent_id]


def descendant_ids(items: Iterable[T], root_id: int) -> set[int]:
    children = _children_map(items)
    out: set[int] = set()
    stack = [root_id]
    while stack:
        for c in children.get(stack.pop(), []):
            if c.id not in out:
                out.add(c.id)
                stack.append(c.id)
    return out


def ancestors(items: Iterable[T], item_id: int) -> list[T]:
    """Ancestors of `item_id`, root first (excluding the item itself)."""
    by_id = {i.id: i for i in items}
    out: list[T] = []
    cur = by_id.get(item_id)
    seen: set[int] = set()
    while cur is not None and cur.parent_id is not None and cur.parent_id not in seen:
        seen.add(cur.parent_id)
        cur = by_id.get(cur.parent_id)
        if cur is not None:
            out.append(cur)
    return list(reversed(out))


def filter_with_ancestors(items: Iterable[T], predicate: Callable[[T], bool]) -> list[T]:
    """Items matching `predicate` plus all their ancestors, original order kept."""
    items = list(items)
    by_id = {i.id: i for i in items}
    keep: set[int] = set()
    for it in items:
        if predicate(it):
            cur: T | None = it
            while cur is not None and cur.id not in keep:
                keep.add(cur.id)
                cur = by_id.get(cur.parent_id) if cur.parent_id is not None else None
    return [i for i in items if i.id in keep]


def label_matches(label: str, query: str) -> bool:
    return bool(query) and query.lower() in label.lower()


def highlight_matches(text: Text, start: int, label: str, query: str) -> None:
    """Style every case-insensitive occurrence of `query` inside `label` (at `start` in `text`)."""
    if not query:
        return
    low, q = label.lower(), query.lower()
    i = low.find(q)
    while i != -1:
        text.stylize(Style(color=theme.YELLOW, underline=True), start + i, start + i + len(q))
        i = low.find(q, i + len(q))


# --------------------------------------------------------------------------
# Widget
# --------------------------------------------------------------------------


class TreeList(ScrollView, Generic[T], can_focus=True):
    """Line-API list of tree rows with a cursor kept by item id across refreshes."""

    DRAFT_ID = -1

    cursor: reactive[int] = reactive(0, always_update=True)

    class CursorMoved(Message):
        def __init__(self, tree: "TreeList") -> None:
            super().__init__()
            self.tree = tree

    def __init__(self, *, id: str | None = None, classes: str | None = None) -> None:
        super().__init__(id=id, classes=classes)
        self.items: list[T] = []
        self.collapsed: set[int] = set()
        self.rows: list[Row[T]] = []
        self.filter_text: str = ""
        self.empty_text: str = "Nothing here yet."
        self.draft: T | None = None
        self._draft_after: int | None = None  # id the draft row follows (sibling add)

    # ---- typed accessors ---------------------------------------------------

    @property
    def todo_app(self) -> "TodoApp":
        return self.app  # type: ignore[return-value]

    @property
    def editor(self) -> "InlineEditor":
        from .editor import InlineEditor

        assert self.parent is not None
        return self.parent.query_one(InlineEditor)

    # ---- data --------------------------------------------------------------

    @property
    def visible_items(self) -> list[T]:
        """Items shown (after filter), with the draft inserted if any."""
        items = self.filtered_items()
        if self.draft is None:
            return items
        out = list(items)
        if self._draft_after is not None:
            for i, it in enumerate(out):
                if it.id == self._draft_after:
                    out.insert(i + 1, self.draft)
                    return out
        out.append(self.draft)
        return out

    def filtered_items(self) -> list[T]:
        return self.items

    def set_items(self, items: list[T], keep_id: int | None = None) -> None:
        if keep_id is None:
            keep_id = self.cursor_id
        old_index = self.cursor
        self.items = list(items)
        self.rebuild(keep_id, old_index)

    def rebuild(self, keep_id: int | None = None, fallback_index: int | None = None) -> None:
        if keep_id is None:
            keep_id = self.cursor_id
        if fallback_index is None:
            fallback_index = self.cursor
        self.rows = build_rows(self.visible_items, self.collapsed)
        index = None
        if keep_id is not None:
            for i, r in enumerate(self.rows):
                if r.item.id == keep_id:
                    index = i
                    break
            if index is None:
                # Item hidden by a collapsed ancestor: put the cursor on the nearest visible ancestor.
                visible = {r.item.id: i for i, r in enumerate(self.rows)}
                for anc in reversed(ancestors(self.visible_items, keep_id)):
                    if anc.id in visible:
                        index = visible[anc.id]
                        break
        if index is None:
            index = min(fallback_index, len(self.rows) - 1)
        self.virtual_size = Size(self.size.width, len(self.rows))
        self.cursor = max(0, index)
        self.refresh()

    @property
    def cursor_row(self) -> Row[T] | None:
        if 0 <= self.cursor < len(self.rows):
            return self.rows[self.cursor]
        return None

    @property
    def cursor_item(self) -> T | None:
        row = self.cursor_row
        return row.item if row else None

    @property
    def cursor_id(self) -> int | None:
        item = self.cursor_item
        return item.id if item else None

    def item_by_id(self, item_id: int | None) -> T | None:
        for it in self.items:
            if it.id == item_id:
                return it
        return None

    def select_id(self, item_id: int) -> None:
        for i, r in enumerate(self.rows):
            if r.item.id == item_id:
                self.cursor = i
                return

    # ---- rendering ---------------------------------------------------------

    def watch_cursor(self, _old: int, new: int) -> None:
        self._scroll_cursor_into_view()
        self.refresh()
        self.post_message(self.CursorMoved(self))

    def _scroll_cursor_into_view(self) -> None:
        height = self.scrollable_content_region.height
        if height <= 0:
            return
        top = int(self.scroll_y)
        if self.cursor < top:
            self.scroll_to(y=self.cursor, animate=False, force=True)
        elif self.cursor >= top + height:
            self.scroll_to(y=self.cursor - height + 1, animate=False, force=True)

    def on_resize(self, _event: events.Resize) -> None:
        self.virtual_size = Size(self.size.width, len(self.rows))
        self._scroll_cursor_into_view()

    def on_focus(self) -> None:
        self.refresh()

    def on_blur(self) -> None:
        self.refresh()

    def render_row(self, row: Row[T], width: int, is_cursor: bool) -> Text:  # pragma: no cover - abstract
        raise NotImplementedError

    def render_line(self, y: int) -> Strip:
        width = self.scrollable_content_region.width
        base = Style(bgcolor=theme.BG, color=theme.TEXT)
        idx = y + int(self.scroll_y)
        if not self.rows:
            height = self.scrollable_content_region.height
            if y == max(0, height // 2 - 1):
                text = Text.from_markup(self.empty_text, style=Style(color=theme.MUTED))
                text.align("center", width)
                return self._strip(text, width, base)
            return Strip.blank(width, base)
        if idx >= len(self.rows):
            return Strip.blank(width, base)
        is_cursor = idx == self.cursor
        text = self.render_row(self.rows[idx], width, is_cursor)
        style = base + Style(bgcolor=theme.CURSOR_BG) if is_cursor else base
        return self._strip(text, width, style)

    def _strip(self, text: Text, width: int, style: Style) -> Strip:
        text.no_wrap = True
        text.end = ""
        text.truncate(width, overflow="ellipsis", pad=True)
        segments = [Segment(s.text, style + s.style if s.style else style) for s in text.render(self.app.console)]
        return Strip(segments).adjust_cell_length(width, style)

    def gutter(self, is_cursor: bool) -> Text:
        if is_cursor and self.has_focus:
            return Text("▌", style=Style(color=theme.ACCENT))
        return Text(" ")

    @staticmethod
    def fold_marker(row: Row[Any]) -> str:
        if not row.has_children:
            return "  "
        return "▾ " if row.expanded else "▸ "

    # ---- mouse -------------------------------------------------------------

    def on_click(self, event: events.Click) -> None:
        idx = event.y + int(self.scroll_y)
        if 0 <= idx < len(self.rows):
            self.cursor = idx
        self.focus()

    # ---- navigation actions -------------------------------------------------

    def action_cursor_down(self) -> None:
        if self.cursor < len(self.rows) - 1:
            self.cursor += 1

    def action_cursor_up(self) -> None:
        if self.cursor > 0:
            self.cursor -= 1

    def action_first(self) -> None:
        if self.rows:
            self.cursor = 0

    def action_last(self) -> None:
        if self.rows:
            self.cursor = len(self.rows) - 1

    def action_collapse(self) -> None:
        row = self.cursor_row
        if row is None:
            return
        if row.has_children and row.expanded:
            self.collapsed.add(row.item.id)
            self.rebuild()
        elif row.item.parent_id is not None:
            self.select_id(row.item.parent_id)

    def action_expand(self) -> None:
        row = self.cursor_row
        if row is not None and row.has_children and not row.expanded:
            self.collapsed.discard(row.item.id)
            self.rebuild()

    def action_toggle_fold(self) -> None:
        row = self.cursor_row
        if row is None or not row.has_children:
            return
        if row.expanded:
            self.collapsed.add(row.item.id)
        else:
            self.collapsed.discard(row.item.id)
        self.rebuild()

    # ---- generic tree editing (subclasses provide the API calls) ------------

    def make_draft(self, parent_id: int | None) -> T:  # pragma: no cover - abstract
        raise NotImplementedError

    async def api_create(self, label: str, parent_id: int | None) -> T:  # pragma: no cover
        raise NotImplementedError

    async def api_move(self, item_id: int, parent_id: int | None, position: int) -> Any:  # pragma: no cover
        raise NotImplementedError

    async def api_delete(self, item_id: int) -> None:  # pragma: no cover
        raise NotImplementedError

    async def api_rename(self, item_id: int, label: str) -> Any:  # pragma: no cover
        raise NotImplementedError

    async def reload(self, keep_id: int | None = None) -> None:  # pragma: no cover
        raise NotImplementedError

    def can_reorder(self) -> bool:
        return True

    def describe_delete(self, item: T, count: int) -> str:
        return f'Delete [b]"{item.label}"[/b]?'

    def label_column(self, row: Row[T]) -> tuple[int, int]:
        """(x, width) of the label text within this widget, for the inline editor."""
        x = 1 + 2 * row.depth + 2
        return x, max(8, self.scrollable_content_region.width - x)

    def editor_origin(self) -> tuple[int, int]:
        """Offset of the cursor row relative to the parent's content region."""
        parent = self.parent
        assert parent is not None
        pr = parent.content_region  # type: ignore[attr-defined]
        x = self.content_region.x - pr.x
        y = self.content_region.y - pr.y + (self.cursor - int(self.scroll_y))
        return x, y

    def open_editor(self, field: str, value: str, x: int, width: int, on_save, on_cancel=None) -> None:
        ox, oy = self.editor_origin()
        self.editor.open(field, value, ox + x, oy, width, on_save=on_save, on_cancel=on_cancel, owner=self)

    def _guard_ready(self) -> bool:
        return self.todo_app.mode == "normal"

    async def action_add_sibling(self) -> None:
        if not self._guard_ready() or not self.can_add():
            return
        cur = self.cursor_item
        self._start_draft(cur.parent_id if cur else None, cur.id if cur else None)

    async def action_add_child(self) -> None:
        if not self._guard_ready() or not self.can_add():
            return
        cur = self.cursor_item
        if cur is None:
            self._start_draft(None, None)
            return
        self.collapsed.discard(cur.id)
        self._start_draft(cur.id, None)

    def can_add(self) -> bool:
        return True

    def _start_draft(self, parent_id: int | None, after_id: int | None) -> None:
        self.draft = self.make_draft(parent_id)
        self._draft_after = after_id
        self.rebuild(keep_id=self.DRAFT_ID)
        row = self.cursor_row
        assert row is not None
        x, width = self.label_column(row)

        async def save(value: str) -> bool:
            label = value.strip()
            if not label:
                self.todo_app.notify("Label cannot be empty", severity="warning")
                return False
            after = self.item_by_id(after_id) if after_id is not None else None
            self._clear_draft()
            created = await self.todo_app.call(self.api_create(label, parent_id))
            if created is None:
                self.rebuild()
                return True
            if after is not None and self.can_reorder() and created.position != after.position + 1:
                await self.todo_app.call(self.api_move(created.id, parent_id, after.position + 1))
            await self.reload(keep_id=created.id)
            return True

        def cancel() -> None:
            self._clear_draft()
            self.rebuild()

        self.open_editor("label", "", x, width, save, cancel)

    def _clear_draft(self) -> None:
        self.draft = None
        self._draft_after = None

    async def action_edit(self, field: str = "label") -> None:
        if not self._guard_ready():
            return
        row = self.cursor_row
        if row is None or field != "label":
            return
        x, width = self.label_column(row)
        item = row.item

        async def save(value: str) -> bool:
            label = value.strip()
            if not label:
                self.todo_app.notify("Label cannot be empty", severity="warning")
                return False
            if label != item.label:
                await self.todo_app.call(self.api_rename(item.id, label))
                await self.reload(keep_id=item.id)
            return True

        self.open_editor("label", item.label, x, width, save)

    async def action_delete(self) -> None:
        if not self._guard_ready():
            return
        item = self.cursor_item
        if item is None:
            return
        count = len(descendant_ids(self.items, item.id))
        from .screens import ConfirmScreen

        def done(confirmed: bool | None) -> None:
            if confirmed:
                self.run_worker(self._delete(item), group="tree-op")

        self.app.push_screen(ConfirmScreen(self.describe_delete(item, count)), done)

    async def _delete(self, item: T) -> None:
        idx = self.cursor
        await self.todo_app.call(self.api_delete(item.id))
        await self.reload()
        if self.rows:
            self.cursor = min(idx, len(self.rows) - 1)
        self.after_delete(item)

    def after_delete(self, item: T) -> None:
        pass

    def _siblings(self, item: T) -> list[T]:
        return children_of(self.items, item.parent_id)

    async def _reorder(self, delta: int) -> None:
        if not self._guard_ready():
            return
        item = self.cursor_item
        if item is None:
            return
        if not self.can_reorder():
            self.todo_app.notify("Switch sort to position (s) to reorder", severity="warning")
            return
        # Aim at the neighbour's position: finished todos that are not shown leave gaps.
        siblings = self._siblings(item)
        new = next((i for i, s in enumerate(siblings) if s.id == item.id), 0) + delta
        if not 0 <= new < len(siblings):
            return
        await self._move(item, item.parent_id, siblings[new].position)

    async def action_move_down(self) -> None:
        await self._reorder(+1)

    async def action_move_up(self) -> None:
        await self._reorder(-1)

    async def action_indent(self) -> None:
        if not self._guard_ready():
            return
        item = self.cursor_item
        if item is None:
            return
        siblings = self._siblings(item)
        idx = next((i for i, s in enumerate(siblings) if s.id == item.id), 0)
        if idx == 0:
            return
        new_parent = siblings[idx - 1]
        self.collapsed.discard(new_parent.id)
        await self._move(item, new_parent.id, len(children_of(self.items, new_parent.id)))

    async def action_dedent(self) -> None:
        if not self._guard_ready():
            return
        item = self.cursor_item
        if item is None or item.parent_id is None:
            return
        parent = self.item_by_id(item.parent_id)
        if parent is None:
            return
        await self._move(item, parent.parent_id, parent.position + 1)

    async def _move(self, item: T, parent_id: int | None, position: int) -> None:
        await self.todo_app.call(self.api_move(item.id, parent_id, position))
        await self.reload(keep_id=item.id)


__all__ = [
    "Row",
    "TreeList",
    "ancestors",
    "build_rows",
    "children_of",
    "descendant_ids",
    "filter_with_ancestors",
    "highlight_matches",
    "label_matches",
]
