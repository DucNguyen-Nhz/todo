"""Textual pilot tests against the mock server (and with the server down)."""

from datetime import date, timedelta

import httpx

from src.todo.api.client import ApiClient
from src.todo.api.models import Todo
from src.todo.tui.app import TodoApp
from src.todo.tui.screens import ConfirmScreen, HelpScreen
from src.todo.tui.views import VIEWS, DoneLog, FocusRow, NextUp, Quadrant, RowList, Stat, heat_level, heatmap_start, quadrant
from src.todo.utils.dates import local_midnight, local_tz

SIZE = (120, 32)


async def wait_for(pilot, cond, timeout=5.0, msg="condition"):
    loops = int(timeout / 0.05)
    for _ in range(loops):
        if cond():
            return
        await pilot.pause(0.05)
    raise AssertionError(f"timed out waiting for {msg}")


def server_todos(base, ws_id):
    """What the list shows: without the seeded history of finished todos."""
    return httpx.get(f"{base}/workspaces/{ws_id}/todos", params={"done_since": local_midnight().isoformat()}).json()


def ws_id(base, label):
    return next(w["id"] for w in httpx.get(f"{base}/workspaces").json() if w["label"] == label)


async def test_todo_lifecycle(mock_server):
    base = mock_server
    health = ws_id(base, "Health")
    app = TodoApp(ApiClient(base))
    async with app.run_test(size=SIZE) as pilot:
        await wait_for(pilot, lambda: len(app.workspaces.rows) == 7, msg="workspaces loaded")
        assert app.workspaces.has_focus

        # Open "Health" (Personal, Home, Health): empty workspace.
        await pilot.press("j", "j", "enter")
        await wait_for(pilot, lambda: app.todos.workspace and app.todos.workspace.label == "Health", msg="open Health")
        assert app.todos.has_focus
        assert app.todos.rows == []
        assert app.query_one("#todo-panel").border_title == "Personal / Health"

        # Add a todo.
        await pilot.press("a")
        assert app.mode == "insert"
        await pilot.press(*"Buy milk", "enter")
        await wait_for(pilot, lambda: [r.item.label for r in app.todos.rows] == ["Buy milk"], msg="todo added")
        assert app.mode == "normal"
        [todo] = server_todos(base, health)
        assert todo["label"] == "Buy milk" and todo["done"] is False

        # Toggle done.
        await pilot.press("space")
        await wait_for(pilot, lambda: app.todos.cursor_item and app.todos.cursor_item.done, msg="toggled")
        assert server_todos(base, health)[0]["done"] is True
        assert app.statusbar.done == 1 and app.statusbar.total == 1

        # Edit due.
        await pilot.press("d")
        assert app.mode == "insert" and app.query_one("#todo-editor").display
        await pilot.press(*"tomorrow", "enter")
        tomorrow = date.today() + timedelta(days=1)
        await wait_for(pilot, lambda: app.todos.cursor_item and app.todos.cursor_item.due == tomorrow, msg="due set")
        assert server_todos(base, health)[0]["due"] == tomorrow.isoformat()

        # Invalid due keeps the editor open; esc cancels.
        await pilot.press("d", "ctrl+u", *"nope", "enter")
        await pilot.pause(0.1)
        assert app.mode == "insert"
        await pilot.press("escape")
        assert app.mode == "normal"
        assert server_todos(base, health)[0]["due"] == tomorrow.isoformat()

        # Urgency, effort.
        await pilot.press("plus", "plus")
        await wait_for(pilot, lambda: app.todos.cursor_item.urgency == 3, msg="urgency")
        await pilot.press("e", *"1h30m", "enter")
        await wait_for(pilot, lambda: app.todos.cursor_item.effort == 90, msg="effort")

        # Delete with confirmation.
        await pilot.press("x")
        await wait_for(pilot, lambda: isinstance(app.screen, ConfirmScreen), msg="confirm")
        await pilot.press("y")
        await wait_for(pilot, lambda: app.todos.rows == [], msg="deleted")
        assert server_todos(base, health) == []


async def test_recurring_toggle_subtask_and_cascade(mock_server):
    base = mock_server
    home = ws_id(base, "Home")
    app = TodoApp(ApiClient(base))
    async with app.run_test(size=SIZE) as pilot:
        await wait_for(pilot, lambda: len(app.workspaces.rows) == 7, msg="workspaces loaded")
        await pilot.press("j", "l")
        await wait_for(pilot, lambda: len(app.todos.rows) == 10, msg="Home todos")

        # Water plants is recurring: toggling advances due and stays open.
        app.todos.select_id(next(r.item.id for r in app.todos.rows if r.item.label == "Water plants"))
        before = app.todos.cursor_item.due
        await pilot.press("space")
        await wait_for(pilot, lambda: app.todos.cursor_item.due != before, msg="due advanced")
        assert app.todos.cursor_item.done is False
        assert app.todos.cursor_item.due > date.today()

        # It shows as done for today, and toggling again undoes instead of completing the next date.
        assert app.done_today(app.todos.cursor_item) is not None
        await pilot.press("space")
        await wait_for(pilot, lambda: app.todos.cursor_item.due == before, msg="undone")
        assert app.done_today(app.todos.cursor_item) is None
        # Two quick presses cancel out as well, also in the matrix.
        await pilot.press("space", "space")
        await wait_for(pilot, lambda: app.todos.cursor_item.due == before and not app._done_today.get(app.todos.cursor_item.id), msg="undone twice")

        # Add a child under "Pay electricity bill", then delete the parent (cascade).
        await pilot.press("g", "A", *"Find invoice", "enter")
        await wait_for(pilot, lambda: any(r.item.label == "Find invoice" for r in app.todos.rows), msg="child")
        child = next(r for r in app.todos.rows if r.item.label == "Find invoice")
        assert child.depth == 1
        await pilot.press("g", "x")
        await wait_for(pilot, lambda: isinstance(app.screen, ConfirmScreen), msg="confirm")
        assert "1 subtask" in app.screen.message
        await pilot.press("y")
        await wait_for(pilot, lambda: len(app.todos.rows) == 9, msg="cascade delete")
        labels = [t["label"] for t in server_todos(base, home)]
        assert "Pay electricity bill" not in labels and "Find invoice" not in labels

        # Cycle sort, search, help.
        await pilot.press("s")
        await wait_for(pilot, lambda: app.todos.sort == "due", msg="sort due")
        await pilot.press("slash", "p", "a")
        assert app.mode == "search"
        await wait_for(pilot, lambda: app.todos.filter_text == "pa", msg="filter")
        await wait_for(pilot, lambda: app.todos.match_count() >= 2, msg="matches")
        await pilot.press("escape")
        await wait_for(pilot, lambda: app.todos.filter_text == "" and app.mode == "normal", msg="filter cleared")
        await pilot.press("question_mark")
        assert isinstance(app.screen, HelpScreen)
        await pilot.press("escape")
        assert not isinstance(app.screen, HelpScreen)


async def test_starts_with_server_down(dead_url):
    app = TodoApp(ApiClient(dead_url, timeout=1.0))
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause(0.3)
        assert app.workspaces.rows == []
        notes = list(app._notifications)
        assert any(n.severity == "error" and "unreachable" in n.title for n in notes)
        # Keys must not crash the app.
        await pilot.press("j", "k", "a", "escape", "tab", "a", "space", "x", "s", "ctrl+r", "slash", "z", "escape")
        await pilot.pause(0.3)
        assert app.is_running
        await pilot.press("q")


async def test_reorder_indent_and_workspace_ops(mock_server):
    base = mock_server
    home = ws_id(base, "Home")
    app = TodoApp(ApiClient(base))
    async with app.run_test(size=SIZE) as pilot:
        await wait_for(pilot, lambda: len(app.workspaces.rows) == 7, msg="workspaces loaded")
        await pilot.press("j", "l")
        await wait_for(pilot, lambda: len(app.todos.rows) == 10, msg="Home todos")

        def top():
            return [t["label"] for t in server_todos(base, home) if t["parent_id"] is None]

        # Add sibling after the first todo: lands at position 1.
        await pilot.press("g", "a", *"Second", "enter")
        await wait_for(pilot, lambda: "Second" in top(), msg="sibling")
        assert top()[:2] == ["Pay electricity bill", "Second"]
        assert app.todos.cursor_item.label == "Second"

        # J / K reorder.
        await pilot.press("K")
        await wait_for(pilot, lambda: top()[0] == "Second", msg="move up")
        await pilot.press("J")
        await wait_for(pilot, lambda: top()[1] == "Second", msg="move down")

        # Indent under previous sibling, then dedent back.
        await pilot.press("greater_than_sign")
        await wait_for(pilot, lambda: "Second" not in top(), msg="indent")
        moved = next(t for t in server_todos(base, home) if t["label"] == "Second")
        assert moved["parent_id"] == next(t["id"] for t in server_todos(base, home) if t["label"] == "Pay electricity bill")
        await pilot.press("less_than_sign")
        await wait_for(pilot, lambda: top()[1] == "Second", msg="dedent")

        # Fold / unfold.
        app.todos.select_id(next(r.item.id for r in app.todos.rows if r.item.label == "Clean apartment"))
        n = len(app.todos.rows)
        await pilot.press("h")
        assert len(app.todos.rows) == n - 2
        await pilot.press("l")
        assert len(app.todos.rows) == n

        # Workspace pane: add child workspace, rename, delete.
        await pilot.press("tab")
        assert app.workspaces.has_focus
        await pilot.press("A", *"Garden", "enter")
        await wait_for(pilot, lambda: any(w.label == "Garden" for w in app.workspaces.items), msg="ws add")
        garden = next(w for w in app.workspaces.items if w.label == "Garden")
        assert garden.parent_id == home
        assert app.workspaces.cursor_item.label == "Garden"
        await pilot.press("i", "ctrl+u", *"Yard", "enter")
        await wait_for(pilot, lambda: app.workspaces.cursor_item.label == "Yard", msg="ws rename")
        await pilot.press("x", "y")
        await wait_for(pilot, lambda: all(w.label != "Yard" for w in app.workspaces.items), msg="ws delete")

        # Workspace search is local.
        await pilot.press("slash", *"hir")
        await wait_for(pilot, lambda: [r.item.label for r in app.workspaces.rows] == ["Work", "Hiring"], msg="ws filter")
        await pilot.press("enter")
        assert app.mode == "normal" and app.workspaces.filter_text == "hir"


async def test_views_switch_and_restore_focus(mock_server):
    app = TodoApp(ApiClient(mock_server))
    async with app.run_test(size=(110, 24)) as pilot:
        await wait_for(pilot, lambda: len(app.workspaces.rows) == 7, msg="workspaces loaded")
        await pilot.press("j", "l")
        await wait_for(pilot, lambda: app.todos.has_focus and len(app.todos.rows) == 10, msg="Home open")

        def shown():
            return [v for v in VIEWS if app.query_one(f"#view-{v}").display]

        for key, view in zip("234", VIEWS[1:]):
            await pilot.press(key)
            await wait_for(pilot, lambda: any(r.entries for r in app.query_one(f"#view-{view}").query(RowList)), msg=view)
            assert shown() == [view]
            assert isinstance(app.focused, RowList)
            # tab stays inside the view, never into the hidden list panes
            await pilot.press("tab")
            assert isinstance(app.focused, RowList) and app.focused in app.query_one(f"#view-{view}").query(RowList)
            # every panel fits a 7-inch (110x24) screen
            assert all(app.screen.region.contains_region(r.region) for r in app.query_one(f"#view-{view}").query(".panel"))

        # List keys must not act on the hidden list.
        before = list(app.todos.items)
        await pilot.press("slash", "s", "x", "a", "i", "J")
        await pilot.pause(0.1)
        assert app.mode == "normal" and app.todos.sort == "position" and app.todos.items == before
        assert not isinstance(app.screen, ConfirmScreen)

        await pilot.press("1")
        assert shown() == ["list"] and app.todos.has_focus

        # Digits are text while editing.
        await pilot.press("a", "4")
        assert app.mode == "insert" and app.view == "list"
        await pilot.press("escape")


async def open_home(pilot, app):
    await wait_for(pilot, lambda: len(app.workspaces.rows) == 7, msg="workspaces loaded")
    await pilot.press("j", "l")
    await wait_for(pilot, lambda: app.todos.has_focus and len(app.todos.rows) == 10, msg="Home open")


async def test_matrix(mock_server):
    base = mock_server
    home = ws_id(base, "Home")
    app = TodoApp(ApiClient(base))
    async with app.run_test(size=(110, 24)) as pilot:
        await open_home(pilot, app)
        await pilot.press("2")

        def box(name):
            return [t.label for t in app.query_one(f"#matrix-{name}", Quadrant).entries]

        await wait_for(pilot, lambda: box("do"), msg="matrix")
        assert box("do") == ["Pay electricity bill", "Clean apartment", "Renew passport"]
        assert box("schedule") == ["Call mom", "Plan new year trip"]
        assert box("quick") == ["Mop kitchen", "Water plants"]

        await pilot.press("m")
        await wait_for(pilot, lambda: "Pay electricity bill" in box("quick"), msg="not important")
        assert next(t for t in server_todos(base, home) if t["label"] == "Pay electricity bill")["important"] is False
        # Cursor is on Clean apartment now; done todos leave the matrix and show as done in the list.
        await pilot.press("space")
        await wait_for(pilot, lambda: "Clean apartment" not in box("do"), msg="done")
        await pilot.press("1")
        await wait_for(pilot, lambda: any(t.done for t in app.todos.items if t.label == "Clean apartment"), msg="list reloaded")


async def test_log_reopen_range_scope(mock_server):
    base = mock_server
    app = TodoApp(ApiClient(base))
    async with app.run_test(size=(110, 24)) as pilot:
        await open_home(pilot, app)
        await pilot.press("3")
        log = app.query_one(DoneLog)
        await wait_for(pilot, lambda: len(log.entries) == 7, msg="week")
        assert str(app.query_one("#log-on-time", Stat)._value.render()) == "6 / 7"

        # Reopen a recurring completion: the old due date comes back.
        await pilot.press("j" if log.entries[0].label != "Call mom" else "g", "u")
        await wait_for(pilot, lambda: len(log.entries) == 6, msg="reopened")
        mom = next(t for t in server_todos(base, ws_id(base, "Home")) if t["label"] == "Call mom")
        assert mom["due"] == date.today().isoformat()

        await pilot.press("w")
        await wait_for(pilot, lambda: len(log.entries) == 3, msg="Home only")
        await pilot.press("w", "t", "t")
        await wait_for(pilot, lambda: log.next_cursor is not None, msg="all time is paged")
        await pilot.press("G", "j")
        await wait_for(pilot, lambda: len(log.entries) > 100 and log.next_cursor is None, msg="second page")


async def test_summary_and_open_todo(mock_server):
    app = TodoApp(ApiClient(mock_server))
    async with app.run_test(size=(110, 24)) as pilot:
        await wait_for(pilot, lambda: len(app.workspaces.rows) == 7, msg="workspaces loaded")
        await pilot.press("4")
        await wait_for(pilot, lambda: app.query_one(NextUp).entries, msg="summary")
        assert [t.label for t in app.query_one(FocusRow).entries] == ["Pay electricity bill"]
        assert app.query_one("#summary-overdue", Stat)._value.value == "1"
        assert app.query_one("#summary-done", Stat)._value.value == "2"
        # enter opens the todo in its own workspace
        await pilot.press("enter")
        await wait_for(pilot, lambda: app.view == "list" and app.todos.cursor_item is not None, msg="list")
        assert app.todos.cursor_item.label == "Pay electricity bill" and app.todos.workspace.label == "Home"


async def test_views_with_server_down(dead_url):
    app = TodoApp(ApiClient(dead_url, timeout=1.0))
    async with app.run_test(size=SIZE) as pilot:
        for key in "234":
            await pilot.press(key)
            await pilot.pause(0.1)
            await pilot.press("j", "k", "g", "G", "space", "m", "u", "t", "w", "enter", "plus", "tab")
        await pilot.pause(0.2)
        assert app.is_running


def test_quadrant_and_heatmap():
    today = date(2026, 12, 13)

    def q(**kw):
        return quadrant(Todo(id=1, workspace_id=1, label="x", **kw), today)

    assert q(important=True, due=today + timedelta(days=3)) == "do"
    assert q(important=True, due=today + timedelta(days=4), urgency=2) == "schedule"
    assert q(urgency=3) == "quick"
    assert q() == "drop"
    assert [heat_level(n) for n in (0, 1, 2, 3, 4, 5, 9)] == [0, 1, 2, 3, 3, 4, 4]
    assert heatmap_start(today) == date(2026, 6, 15)


def test_local_tz_on_macos(monkeypatch):
    monkeypatch.delenv("TZ", raising=False)
    monkeypatch.setattr("os.path.realpath", lambda _: "/private/var/db/timezone/tz/2026b.1.0/zoneinfo/Asia/Ho_Chi_Minh")
    assert local_tz() == "Asia/Ho_Chi_Minh"


def test_local_tz(monkeypatch):
    monkeypatch.setenv("TZ", "Asia/Ho_Chi_Minh")
    assert local_tz() == "Asia/Ho_Chi_Minh"
    monkeypatch.setenv("TZ", "Not/AZone")
    assert local_tz()[0] in "+-" and len(local_tz()) == 6
