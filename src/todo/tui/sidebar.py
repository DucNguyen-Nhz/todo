from collections import defaultdict
from typing import Dict, List

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalGroup
from textual.message import Message
from textual.widgets import Label, ListItem, ListView

from src.todo.dto.task import Group
from src.todo.repository.groups import GroupRepository


class GroupItem(ListItem):
    """One row in the sidebar. Keeps a reference to its group and tree depth."""

    def __init__(self, group: Group, depth: int, has_children: bool, expanded: bool):
        if has_children:
            marker = "▾ " if expanded else "▸ "
        else:
            marker = "  "
        indent = "  " * depth
        super().__init__(Label(f"{indent}{marker}{group.label}"))
        self.group = group


class Sidebar(VerticalGroup):
    """Dooit-style workspace pane: nested groups, vim keys, expand/collapse."""

    DEFAULT_CSS = """
    Sidebar {
        width: 30%;
        height: 1fr;
    }
    Sidebar > ListView {
        height: 1fr;
    }
    Sidebar > ListView > GroupItem.--highlight {
        text-style: bold;
    }
    """

    BINDINGS = [
        Binding("j,down", "cursor_down", "Down", show=False),
        Binding("k,up", "cursor_up", "Up", show=False),
        Binding("g", "first", "Top", show=False),
        Binding("G", "last", "Bottom", show=False),
        Binding("z", "toggle_expand", "Expand/Collapse"),
        Binding("l,enter", "open", "Open"),
    ]

    class GroupSelected(Message):
        """Posted when a group is opened, so the task pane can load its tasks."""

        def __init__(self, group: Group):
            super().__init__()
            self.group = group

    def __init__(self, repo: GroupRepository, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.repo = repo
        self.collapsed: set[int] = set()
        self.groups: List[Group] = []

    def compose(self) -> ComposeResult:
        yield ListView(id="group-list")

    def on_mount(self) -> None:
        lv = self.list_view
        lv.border_title = "Workspaces"
        self.groups = [g for g in self.repo.get_list() if g.label]
        lv.extend(self._build_items())
        lv.index = 0 if self.groups else None

    @property
    def list_view(self) -> ListView:
        return self.query_one("#group-list", ListView)

    # ---- tree building -------------------------------------------------

    def _build_items(self) -> List[GroupItem]:
        children: Dict[int | None, List[Group]] = defaultdict(list)
        ids = {g.id for g in self.groups}
        for g in self.groups:
            # Orphans (parent missing) are shown at the top level.
            parent = g.parent if g.parent in ids else None
            children[parent].append(g)

        items: List[GroupItem] = []

        def walk(parent: int | None, depth: int) -> None:
            for g in children[parent]:
                has_children = bool(children.get(g.id))
                expanded = g.id not in self.collapsed
                items.append(GroupItem(g, depth, has_children, expanded))
                if has_children and expanded:
                    walk(g.id, depth + 1)

        walk(None, 0)
        return items

    async def refresh_groups(self, reload: bool = False) -> None:
        lv = self.list_view
        current = self.highlighted_group
        if reload:
            self.groups = [g for g in self.repo.get_list() if g.label]

        await lv.clear()
        items = self._build_items()
        await lv.extend(items)

        # Keep the cursor on the same group after a rebuild.
        index = 0 if items else None
        if current is not None:
            for i, item in enumerate(items):
                if item.group.id == current.id:
                    index = i
                    break
        lv.index = index

    @property
    def highlighted_group(self) -> Group | None:
        item = self.list_view.highlighted_child
        return item.group if isinstance(item, GroupItem) else None

    # ---- actions -------------------------------------------------------

    def action_cursor_down(self) -> None:
        self.list_view.action_cursor_down()

    def action_cursor_up(self) -> None:
        self.list_view.action_cursor_up()

    def action_first(self) -> None:
        if self.list_view.children:
            self.list_view.index = 0

    def action_last(self) -> None:
        count = len(self.list_view.children)
        if count:
            self.list_view.index = count - 1

    async def action_toggle_expand(self) -> None:
        group = self.highlighted_group
        if group is None or group.id is None:
            return
        if group.id in self.collapsed:
            self.collapsed.remove(group.id)
        else:
            self.collapsed.add(group.id)
        await self.refresh_groups()

    def action_open(self) -> None:
        group = self.highlighted_group
        if group is not None:
            self.post_message(self.GroupSelected(group))

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        # Mouse click / enter inside the ListView.
        event.stop()
        if isinstance(event.item, GroupItem):
            self.post_message(self.GroupSelected(event.item.group))
