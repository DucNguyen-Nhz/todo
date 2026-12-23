"""Single keymap table (API.md "Keymap"). Used for bindings and the `?` help screen."""

from __future__ import annotations

from dataclasses import dataclass

from textual.binding import Binding

# Scopes: "global" (any pane), "rows" (anything with a cursor), "tree" (both list panes), "todos",
# "workspaces", "items" (todo rows of matrix and summary), "matrix", "log".


@dataclass(frozen=True)
class Key:
    keys: str  # Textual key names, comma separated
    action: str
    scope: str
    label: str = ""  # help-screen key label; "" = covered by another row
    help: str = ""


KEYMAP: list[Key] = [
    Key("j,down", "cursor_down", "rows", "j / k", "move"),
    Key("k,up", "cursor_up", "rows"),
    Key("g,home", "first", "rows", "g / G", "top / bottom"),
    Key("G,end", "last", "rows"),
    Key("h,left", "collapse", "tree", "h / l", "fold / unfold / open"),
    Key("l,right", "expand", "todos"),
    Key("l,right,enter", "open", "workspaces"),
    Key("z", "toggle_fold", "tree", "z", "toggle fold"),
    Key("tab", "app.switch_pane", "global", "tab", "switch pane"),
    Key("a", "add_sibling", "tree", "a / A", "add / add child"),
    Key("A", "add_child", "tree"),
    Key("x", "delete", "tree", "x", "delete"),
    Key("space,c", "toggle_done", "todos", "space", "toggle done"),
    Key("plus,equals_sign", "urgency(1)", "todos", "+ / -", "urgency"),
    Key("minus", "urgency(-1)", "todos"),
    Key("space,c", "toggle_done", "items"),
    Key("enter", "open", "items", "enter", "open in list"),
    Key("plus,equals_sign", "urgency(1)", "items"),
    Key("minus", "urgency(-1)", "items"),
    Key("m", "important", "matrix", "m", "important (matrix)"),
    Key("u", "reopen", "log", "u", "reopen (log)"),
    Key("t", "cycle_range", "log", "t / w", "time range / scope (log)"),
    Key("w", "toggle_scope", "log"),
    Key("J", "move_down", "tree", "J / K", "move item"),
    Key("K", "move_up", "tree"),
    Key("greater_than_sign", "indent", "tree", "> / <", "indent / dedent"),
    Key("less_than_sign", "dedent", "tree"),
    Key("i", "edit('label')", "tree", "i d e r", "edit label/due/eff/recur"),
    Key("d", "edit('due')", "todos"),
    Key("e", "edit('effort')", "todos"),
    Key("r", "edit('recurrence')", "todos"),
    Key("1", "app.show_view('list')", "global", "1-4", "list/matrix/log/summary"),
    Key("2", "app.show_view('matrix')", "global"),
    Key("3", "app.show_view('log')", "global"),
    Key("4", "app.show_view('summary')", "global"),
    Key("slash", "app.search", "global", "/", "search"),
    Key("s", "app.cycle_sort", "global", "s", "cycle sort"),
    Key("question_mark", "app.help", "global", "?", "help"),
    Key("ctrl+r", "app.reload", "global", "ctrl+r", "reload from API"),
    Key("q", "app.quit", "global", "q", "quit"),
]


def bindings(*scopes: str) -> list[Binding]:
    return [Binding(k.keys, k.action, k.help or k.action, show=False) for k in KEYMAP if k.scope in scopes]


def help_rows() -> list[tuple[str, str]]:
    return [(k.label, k.help) for k in KEYMAP if k.label]


STATUS_HINTS = "?:help  a:add  A:child  space:done  i:edit  /:search  q:quit"
VIEW_HINTS = {
    "matrix": "?:help  space:done  m:important  +/-:urgency  tab:box  q:quit",
    "log": "?:help  u:reopen  t:range  w:scope  1-4:view  q:quit",
    "summary": "?:help  space:done  enter:open  1-4:view  tab:next  q:quit",
}
