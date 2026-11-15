from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, Footer, Header, Input, ListItem, ListView, Label

from src.todo.repository.groups import GroupRepository
from src.todo.repository.tasks import TaskRepository
from src.todo.tui.sidebar import Sidebar

class TodoApp(App):
    CSS = """
    Screen {
        padding: 1 2;
    }
    Horizontal {
        height: auto;
        margin-bottom: 1;
    }
    Input {
        width: 1fr;
        margin-right: 1;
    }
    ListView {
        height: 1fr;
        border: solid $accent;
    }
    ListItem {
        padding: 0 1;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
    ]

    def __init__(self, tasks: TaskRepository, groups: GroupRepository, *args):
        self.groups = groups
        self.tasks = tasks
        super().__init__(*args)

    def compose(self) -> ComposeResult:
        yield Header()
        yield Sidebar(self.groups)
        yield Footer()
    

    def action_switch_tab(self):
        ...
