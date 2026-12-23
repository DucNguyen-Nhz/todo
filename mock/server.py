#!/usr/bin/env python3
"""DEV-ONLY mock of the todo REST API described in ../API.md.

This is a throwaway, in-memory stand-in so the TUI and web clients can run
before the real backend exists. It is NOT the real backend: no persistence,
no auth, a single global lock, and minimal validation. Data resets on restart.

Usage:
    python mock/server.py [--port 8000] [--host 127.0.0.1] [--empty]

Standard library only.
"""

from __future__ import annotations

import argparse
import calendar
import json
import random
import re
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone, tzinfo
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

API_PREFIX = "/api/v1"
ALLOWED_ORIGINS = {"http://localhost:5173", "http://127.0.0.1:5173"}
RECURRENCE_RE = re.compile(r"^\d+[dwmy]$")
ICONS = ("home", "heart", "code", "people", "star", "book", "cart", "folder")
EVENT_KINDS = ("created", "completed", "reopened", "updated", "moved", "deleted")
SORT_KEYS = ("position", "due", "urgency", "label", "created")


class HttpError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def bad(message: str) -> HttpError:
    return HttpError(400, "invalid_request", message)


def not_found(what: str) -> HttpError:
    return HttpError(404, "not_found", f"{what} not found")


_fake_now: datetime | None = None


@contextmanager
def clock(at: datetime):
    """Seed helper: everything written inside happens at `at`."""
    global _fake_now
    _fake_now = at
    try:
        yield
    finally:
        _fake_now = None


def now_iso() -> str:
    now = _fake_now or datetime.now(timezone.utc)
    return now.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_dt(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def today_in(tz: tzinfo) -> date:
    return parse_dt(now_iso()).astimezone(tz).date()


def add_months(d: date, months: int) -> date:
    month0 = d.month - 1 + months
    year = d.year + month0 // 12
    month = month0 % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def advance(d: date, recurrence: str) -> date:
    n, unit = int(recurrence[:-1]), recurrence[-1]
    if n <= 0:
        raise bad("recurrence interval must be positive")
    if unit == "d":
        return d + timedelta(days=n)
    if unit == "w":
        return d + timedelta(weeks=n)
    if unit == "m":
        return add_months(d, n)
    return add_months(d, 12 * n)


# --------------------------------------------------------------------------
# In-memory store
# --------------------------------------------------------------------------


class Store:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.workspaces: dict[int, dict[str, Any]] = {}
        self.todos: dict[int, dict[str, Any]] = {}
        self.events: list[dict[str, Any]] = []  # append-only, oldest first
        self._ws_seq = 0
        self._todo_seq = 0

    # ---- generic helpers -------------------------------------------------

    @staticmethod
    def _siblings(table: dict[int, dict], parent_id: int | None, **match: Any) -> list[dict]:
        rows = [
            r
            for r in table.values()
            if r["parent_id"] == parent_id and all(r[k] == v for k, v in match.items())
        ]
        return sorted(rows, key=lambda r: (r["position"], r["id"]))

    @staticmethod
    def _renumber(rows: list[dict]) -> None:
        for i, r in enumerate(rows):
            r["position"] = i

    @staticmethod
    def _descendants(table: dict[int, dict], root_id: int) -> set[int]:
        out: set[int] = set()
        frontier = [root_id]
        while frontier:
            pid = frontier.pop()
            for r in table.values():
                if r["parent_id"] == pid and r["id"] not in out:
                    out.add(r["id"])
                    frontier.append(r["id"])
        return out

    def _move(self, table: dict[int, dict], row: dict, parent_id: int | None, position: int, **scope: Any) -> None:
        old = [r for r in self._siblings(table, row["parent_id"], **scope) if r["id"] != row["id"]]
        self._renumber(old)
        new = [r for r in self._siblings(table, parent_id, **scope) if r["id"] != row["id"]]
        position = max(0, min(position, len(new)))
        new.insert(position, row)
        row["parent_id"] = parent_id
        self._renumber(new)

    # ---- events ----------------------------------------------------------

    def log(self, t: dict, kind: str, data: dict[str, Any]) -> None:
        self.events.append(
            {
                "id": len(self.events) + 1,
                "todo_id": t["id"],
                "workspace_id": t["workspace_id"],
                "label": t["label"],
                "kind": kind,
                "at": now_iso(),
                "data": data,
            }
        )

    def cancelled(self) -> set[int]:
        """Ids of completions undone by a later `reopened` event."""
        return {e["data"]["event_id"] for e in self.events if e["kind"] == "reopened"}

    def _complete(self, t: dict, tz: tzinfo, next_due: str | None = None) -> None:
        parent = self.todos.get(t["parent_id"])
        self.log(
            t,
            "completed",
            {
                "due": t["due"],
                "effort": t["effort"],
                "on_time": t["due"] is None or today_in(tz) <= date.fromisoformat(t["due"]),
                "recurring": next_due is not None,
                "next_due": next_due,
                "recurrence": t["recurrence"],
                "parent_label": parent["label"] if parent else None,
            },
        )

    def set_done(self, t: dict, done: bool, tz: tzinfo) -> None:
        if t["done"] == done:
            return
        if done:
            self._complete(t, tz)
        else:
            gone = self.cancelled()
            last = [e for e in self.events if e["todo_id"] == t["id"] and e["kind"] == "completed" and e["id"] not in gone]
            self.log(t, "reopened", {"event_id": last[-1]["id"] if last else None})
        t["done"] = done
        t["completed_at"] = now_iso() if done else None

    def reopen_event(self, event_id: int) -> dict:
        ev = next((e for e in self.events if e["id"] == event_id), None)
        if ev is None:
            raise not_found(f"event {event_id}")
        t = self.get_todo(ev["todo_id"])
        recurring = ev["data"].get("recurring")
        if ev["kind"] != "completed" or event_id in self.cancelled() or not (recurring or t["done"]):
            raise HttpError(409, "conflict", "not an active completion")
        self.log(t, "reopened", {"event_id": event_id})
        if recurring:
            t["due"] = ev["data"]["due"]
        else:
            t["done"] = False
            t["completed_at"] = None
        t["updated_at"] = now_iso()
        return t

    # ---- workspaces ------------------------------------------------------

    def get_ws(self, ws_id: int) -> dict:
        ws = self.workspaces.get(ws_id)
        if ws is None:
            raise not_found(f"workspace {ws_id}")
        return ws

    def create_ws(self, label: str, parent_id: int | None, icon: str | None = None) -> dict:
        if parent_id is not None:
            self.get_ws(parent_id)
        self._ws_seq += 1
        ws = {
            "id": self._ws_seq,
            "label": label,
            "parent_id": parent_id,
            "icon": icon,
            "position": len(self._siblings(self.workspaces, parent_id)),
            "created_at": now_iso(),
        }
        self.workspaces[ws["id"]] = ws
        return ws

    def delete_ws(self, ws_id: int) -> None:
        ws = self.get_ws(ws_id)
        doomed = {ws_id} | self._descendants(self.workspaces, ws_id)
        for t in [t for t in self.todos.values() if t["workspace_id"] in doomed]:
            self.log(t, "deleted", {"cascade_from": ws_id})
            del self.todos[t["id"]]
        for wid in doomed:
            del self.workspaces[wid]
        self._renumber(self._siblings(self.workspaces, ws["parent_id"]))

    def move_ws(self, ws_id: int, parent_id: int | None, position: int) -> dict:
        ws = self.get_ws(ws_id)
        if parent_id is not None:
            self.get_ws(parent_id)
            if parent_id == ws_id or parent_id in self._descendants(self.workspaces, ws_id):
                raise HttpError(409, "conflict", "move would create a cycle")
        self._move(self.workspaces, ws, parent_id, position)
        return ws

    # ---- todos -----------------------------------------------------------

    def get_todo(self, todo_id: int) -> dict:
        t = self.todos.get(todo_id)
        if t is None:
            raise not_found(f"todo {todo_id}")
        return t

    def create_todo(self, data: dict) -> dict:
        ws_id = data["workspace_id"]
        self.get_ws(ws_id)
        parent_id = data.get("parent_id")
        if parent_id is not None:
            parent = self.todos.get(parent_id)
            if parent is None:
                raise bad(f"parent todo {parent_id} does not exist")
            if parent["workspace_id"] != ws_id:
                raise bad("parent todo is in another workspace")
        self._todo_seq += 1
        ts = now_iso()
        t = {
            "id": self._todo_seq,
            "workspace_id": ws_id,
            "parent_id": parent_id,
            "label": data["label"],
            "done": False,
            "due": data.get("due"),
            "urgency": data.get("urgency", 1),
            "important": data.get("important", False),
            "effort": data.get("effort"),
            "recurrence": data.get("recurrence"),
            "notes": data.get("notes") or "",
            "completed_at": None,
            "position": len(self._siblings(self.todos, parent_id, workspace_id=ws_id)),
            "created_at": ts,
            "updated_at": ts,
        }
        self.todos[t["id"]] = t
        self.log(t, "created", {k: t[k] for k in ("parent_id", "due", "urgency", "effort", "recurrence")})
        return t

    def delete_todo(self, todo_id: int) -> None:
        t = self.get_todo(todo_id)
        for tid in sorted({todo_id} | self._descendants(self.todos, todo_id)):
            self.log(self.todos[tid], "deleted", {"cascade_from": None if tid == todo_id else todo_id})
            del self.todos[tid]
        self._renumber(self._siblings(self.todos, t["parent_id"], workspace_id=t["workspace_id"]))

    def toggle_todo(self, todo_id: int, tz: tzinfo) -> dict:
        t = self.get_todo(todo_id)
        if t["done"] or not t["recurrence"]:
            self.set_done(t, not t["done"], tz)
        else:
            today = today_in(tz)
            d = date.fromisoformat(t["due"]) if t["due"] else today
            d = advance(d, t["recurrence"])
            while d <= today:
                d = advance(d, t["recurrence"])
            self._complete(t, tz, next_due=d.isoformat())
            t["due"] = d.isoformat()
        t["updated_at"] = now_iso()
        return t

    def move_todo(self, todo_id: int, parent_id: int | None, position: int) -> dict:
        t = self.get_todo(todo_id)
        if parent_id is not None:
            parent = self.todos.get(parent_id)
            if parent is None:
                raise bad(f"parent todo {parent_id} does not exist")
            if parent["workspace_id"] != t["workspace_id"]:
                raise HttpError(409, "conflict", "parent todo is in another workspace")
            if parent_id == todo_id or parent_id in self._descendants(self.todos, todo_id):
                raise HttpError(409, "conflict", "move would create a cycle")
        before = {k: t[k] for k in ("parent_id", "position")}
        self._move(self.todos, t, parent_id, position, workspace_id=t["workspace_id"])
        self.log(t, "moved", {"from": before, "to": {k: t[k] for k in ("parent_id", "position")}})
        t["updated_at"] = now_iso()
        return t

    def list_todos(self, ws_id: int, sort: str, q: str | None, done_since: datetime | None = None) -> list[dict]:
        self.get_ws(ws_id)
        rows = [t for t in self.todos.values() if t["workspace_id"] == ws_id]
        if done_since:
            old: set[int] = set()
            for root in self._siblings(self.todos, None, workspace_id=ws_id):
                tree = {root["id"]} | self._descendants(self.todos, root["id"])
                if all(self.todos[i]["done"] and parse_dt(self.todos[i]["completed_at"]) < done_since for i in tree):
                    old |= tree
            rows = [t for t in rows if t["id"] not in old]
        if q:
            by_id = {t["id"]: t for t in rows}
            keep: set[int] = set()
            needle = q.lower()
            for t in rows:
                if needle in t["label"].lower():
                    cur: dict | None = t
                    while cur is not None and cur["id"] not in keep:
                        keep.add(cur["id"])
                        cur = by_id.get(cur["parent_id"]) if cur["parent_id"] is not None else None
            rows = [t for t in rows if t["id"] in keep]

        def key(t: dict):
            if sort == "due":
                return (t["due"] is None, t["due"] or "", t["position"])
            if sort == "urgency":
                return (-t["urgency"], t["position"])
            if sort == "label":
                return (t["label"].lower(), t["position"])
            if sort == "created":
                return (t["created_at"], t["id"])
            return (t["position"], t["id"])

        # Depth-first, siblings ordered by the sort key.
        children: dict[int | None, list[dict]] = {}
        ids = {t["id"] for t in rows}
        for t in rows:
            parent = t["parent_id"] if t["parent_id"] in ids else None
            children.setdefault(parent, []).append(t)
        out: list[dict] = []

        def walk(pid: int | None) -> None:
            for t in sorted(children.get(pid, []), key=key):
                out.append(t)
                walk(t["id"])

        walk(None)
        return out

    def all_todos(self, done: bool | None) -> list[dict]:
        rows = [t for t in self.todos.values() if done is None or t["done"] == done]
        return sorted(rows, key=lambda t: (t["due"] is None, t["due"] or "", -t["urgency"], t["id"]))

    # ---- reports ---------------------------------------------------------

    def scope(self, ws_id: int | None, children: bool) -> set[int] | None:
        if ws_id is None:
            return None
        self.get_ws(ws_id)
        return {ws_id} | (self._descendants(self.workspaces, ws_id) if children else set())

    def events_in(self, r: "Range") -> list[dict]:
        """Events of the range, cancelled completions left out, oldest first."""
        gone = self.cancelled()
        return [
            e
            for e in self.events
            if e["id"] not in gone and (r.ws is None or e["workspace_id"] in r.ws) and r.start <= r.day(e) <= r.end
        ]

    def todos_in(self, r: "Range") -> list[dict]:
        return [t for t in self.todos.values() if not t["done"] and (r.ws is None or t["workspace_id"] in r.ws)]

    def streak_days(self, r: "Range") -> int:
        gone = self.cancelled()
        days = {
            r.day(e)
            for e in self.events
            if e["kind"] == "completed" and e["id"] not in gone and (r.ws is None or e["workspace_id"] in r.ws)
        }
        d = r.today if r.today in days else r.today - timedelta(days=1)
        n = 0
        while d in days:
            n += 1
            d -= timedelta(days=1)
        return n

    # ---- seed ------------------------------------------------------------

    def seed(self) -> None:
        today = date.today()

        def d(days: int) -> str:
            return (today + timedelta(days=days)).isoformat()

        personal = self.create_ws("Personal", None)
        home = self.create_ws("Home", personal["id"], "home")
        health = self.create_ws("Health", personal["id"], "heart")
        work = self.create_ws("Work", None)
        backend = self.create_ws("Backend API", work["id"], "code")
        hiring = self.create_ws("Hiring", work["id"], "people")
        self.create_ws("Side projects", None, "star")

        def todo(ws: dict, label: str, parent: dict | None = None, **kw: Any) -> dict:
            t = self.create_todo(
                {"workspace_id": ws["id"], "label": label, "parent_id": parent["id"] if parent else None, **kw}
            )
            return t

        todo(home, "Pay electricity bill", due=d(-1), urgency=4, effort=60, important=True)
        clean = todo(home, "Clean apartment", due=d(1), urgency=2, effort=180, important=True)
        vac = todo(home, "Vacuum living room", clean, due=d(0), urgency=1, effort=60)
        todo(home, "Mop kitchen", clean, due=d(1), urgency=1, effort=60)
        plants = todo(home, "Water plants", due=d(2), urgency=1, recurrence="3d")
        mom = todo(home, "Call mom", due=d(7), urgency=2, recurrence="1w", important=True)
        todo(home, "Renew passport", due=d(26), urgency=3, effort=120, important=True)
        trip = todo(home, "Plan new year trip", urgency=1, effort=480, important=True)
        todo(home, "Book flights", trip, urgency=2, effort=60)
        todo(home, "Pack luggage", trip, effort=90)

        todo(backend, "Design REST contract", due=d(0), urgency=3, effort=120)
        todo(backend, "Write migrations", due=d(3), urgency=2, effort=90)
        todo(backend, "Daily standup", due=d(1), recurrence="1d", effort=15)
        todo(hiring, "Review CVs", due=d(2), urgency=2, effort=60)
        todo(hiring, "Schedule interviews", urgency=1)

        # History for the tracker: the last few days, then 25 weeks of random completions.
        local = datetime.now().astimezone().tzinfo
        assert local is not None

        def at(days: int, hour: int, minute: int) -> datetime:
            day = today + timedelta(days=days)
            when = datetime(day.year, day.month, day.day, hour, minute, tzinfo=local)
            return min(when, datetime.now(local))

        def finish(ws: dict, label: str, when: datetime, due: int | None = None, effort: int | None = None) -> None:
            with clock(when):
                t = todo(ws, label, due=None if due is None else d(due), effort=effort)
                self.set_done(t, True, local)

        rnd = random.Random(7)
        pool = [
            (home, ("Buy groceries", "Do laundry", "Fix shelf", "Take out recycling")),
            (health, ("Morning run", "Refill prescription")),
            (backend, ("Review PR", "Fix flaky test", "Update docs")),
            (hiring, ("Phone screen", "Write feedback")),
        ]
        for back in range(181, 6, -1):
            weekend = (today - timedelta(days=back)).weekday() >= 5
            if rnd.random() < (0.5 if weekend else 0.28):
                continue
            for i in range(1 + int(rnd.random() * rnd.random() * 5)):
                ws, labels = rnd.choice(pool)
                due = -back - 1 if rnd.random() < 0.15 else -back
                finish(ws, rnd.choice(labels), at(-back, 9 + i, rnd.randrange(60)), due, rnd.choice((15, 30, 60, None)))

        finish(home, "Take out recycling", at(-3, 20, 10), -3, 15)
        finish(hiring, "Reply to candidate", at(-2, 11, 0), -2, 30)
        finish(backend, "Review PR #214", at(-2, 16, 30), -3, 120)
        finish(health, "Book dentist", at(-1, 9, 15), -1, 15)

        def repeat(t: dict, when: datetime, due: int) -> None:
            final, t["due"] = t["due"], d(due)
            with clock(when):
                self._complete(t, local, next_due=final)
            t["due"] = final

        repeat(plants, at(-1, 18, 40), -1)
        repeat(mom, at(0, 10, 5), 0)
        with clock(at(0, 11, 20)):
            self.set_done(vac, True, local)


STORE = Store()


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------


def v_label(v: Any, limit: int = 500) -> str:
    if not isinstance(v, str) or not v.strip():
        raise bad("label must be a non-empty string")
    if len(v.strip()) > limit:
        raise bad(f"label must have at most {limit} characters")
    return v.strip()


def v_opt_int(name: str, v: Any) -> int | None:
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int):
        raise bad(f"{name} must be an integer or null")
    return v


def v_due(v: Any) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str):
        raise bad("due must be YYYY-MM-DD or null")
    try:
        return date.fromisoformat(v).isoformat()
    except ValueError:
        raise bad("due must be YYYY-MM-DD or null") from None


def v_urgency(v: Any) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 4:
        raise bad("urgency must be an integer 1-4")
    return v


def v_effort(v: Any) -> int | None:
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise bad("effort must be a non-negative integer (minutes) or null")
    return v


def v_recurrence(v: Any) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str) or not RECURRENCE_RE.match(v) or int(v[:-1]) <= 0:
        raise bad("recurrence must match ^\\d+[dwmy]$ (e.g. 1d, 2w, 1m) or null")
    return v


def v_bool(name: str, v: Any) -> bool:
    if not isinstance(v, bool):
        raise bad(f"{name} must be a boolean")
    return v


def v_icon(v: Any) -> str | None:
    if v is not None and v not in ICONS:
        raise bad(f"icon must be one of {', '.join(ICONS)} or null")
    return v


def v_notes(v: Any) -> str:
    if v is None:
        return ""
    if not isinstance(v, str):
        raise bad("notes must be a string")
    return v


def q_one(query: dict, name: str) -> str | None:
    return (query.get(name) or [None])[0] or None


def q_bool(query: dict, name: str, default: bool | None) -> bool | None:
    v = q_one(query, name)
    if v is None:
        return default
    if v not in ("true", "false"):
        raise bad(f"{name} must be true or false")
    return v == "true"


def q_int(query: dict, name: str) -> int | None:
    v = q_one(query, name)
    if v is None:
        return None
    if not v.isdigit():
        raise bad(f"{name} must be an integer")
    return int(v)


def q_tz(query: dict) -> tzinfo:
    v = q_one(query, "tz") or "UTC"
    m = re.match(r"^([+-])(\d{2}):(\d{2})$", v)
    try:
        if m:
            off = timedelta(hours=int(m[2]), minutes=int(m[3]))
            return timezone(-off if m[1] == "-" else off)
        return ZoneInfo(v)
    except Exception:
        raise bad(f"unknown tz {v!r}") from None


class Range:
    """The common report query parameters."""

    def __init__(self, query: dict) -> None:
        self.tz = q_tz(query)
        self.tz_name = q_one(query, "tz") or "UTC"
        self.today = today_in(self.tz)
        try:
            self.end = date.fromisoformat(q_one(query, "to") or self.today.isoformat())
            self.start = date.fromisoformat(q_one(query, "from") or (self.end - timedelta(days=29)).isoformat())
        except ValueError:
            raise bad("from / to must be YYYY-MM-DD") from None
        if self.start > self.end:
            raise bad("from must not be after to")
        self.ws = STORE.scope(q_int(query, "workspace_id"), bool(q_bool(query, "include_children", True)))

    def day(self, event: dict) -> date:
        return parse_dt(event["at"]).astimezone(self.tz).date()


def v_position(v: Any) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise bad("position must be a non-negative integer")
    return v


def require_obj(body: Any) -> dict:
    if not isinstance(body, dict):
        raise bad("body must be a JSON object")
    return body


def check_unknown(body: dict, allowed: set[str]) -> None:
    extra = set(body) - allowed
    if extra:
        raise bad(f"unknown field(s): {', '.join(sorted(extra))}")


# --------------------------------------------------------------------------
# Handlers
# --------------------------------------------------------------------------


def h_list_ws(_m, _q, _b):
    rows = sorted(STORE.workspaces.values(), key=lambda w: (w["parent_id"] or 0, w["position"]))
    return 200, rows


def h_create_ws(_m, _q, body):
    body = require_obj(body)
    check_unknown(body, {"label", "parent_id", "icon"})
    return 201, STORE.create_ws(
        v_label(body.get("label"), 255), v_opt_int("parent_id", body.get("parent_id")), v_icon(body.get("icon"))
    )


def h_patch_ws(m, _q, body):
    body = require_obj(body)
    check_unknown(body, {"label", "icon"})
    ws = STORE.get_ws(int(m["id"]))
    updates: dict[str, Any] = {}
    if "label" in body:
        updates["label"] = v_label(body["label"], 255)
    if "icon" in body:
        updates["icon"] = v_icon(body["icon"])
    ws.update(updates)
    return 200, ws


def h_delete_ws(m, _q, _b):
    STORE.delete_ws(int(m["id"]))
    return 204, None


def h_move_ws(m, _q, body):
    body = require_obj(body)
    if "parent_id" not in body or "position" not in body:
        raise bad("parent_id and position are required")
    return 200, STORE.move_ws(
        int(m["id"]), v_opt_int("parent_id", body["parent_id"]), v_position(body["position"])
    )


def h_list_todos(m, query, _b):
    sort = query.get("sort", ["position"])[0] or "position"
    if sort not in SORT_KEYS:
        raise bad(f"sort must be one of {', '.join(SORT_KEYS)}")
    q = query.get("q", [None])[0]
    since = q_one(query, "done_since")
    try:
        done_since = parse_dt(since) if since else None
        if done_since and done_since.tzinfo is None:
            raise ValueError
    except ValueError:
        raise bad("done_since must be an ISO datetime with a zone") from None
    return 200, STORE.list_todos(int(m["id"]), sort, q, done_since)


def h_all_todos(_m, query, _b):
    return 200, STORE.all_todos(q_bool(query, "done", None))


def h_create_todo(_m, _q, body):
    body = require_obj(body)
    check_unknown(body, {"workspace_id", "label", "parent_id", "due", "urgency", "important", "effort", "recurrence", "notes"})
    ws_id = v_opt_int("workspace_id", body.get("workspace_id"))
    if ws_id is None:
        raise bad("workspace_id is required")
    data: dict[str, Any] = {
        "workspace_id": ws_id,
        "label": v_label(body.get("label")),
        "parent_id": v_opt_int("parent_id", body.get("parent_id")),
        "due": v_due(body.get("due")),
        "effort": v_effort(body.get("effort")),
        "recurrence": v_recurrence(body.get("recurrence")),
        "notes": v_notes(body.get("notes")),
    }
    if body.get("important") is not None:
        data["important"] = v_bool("important", body["important"])
    if body.get("urgency") is not None:
        data["urgency"] = v_urgency(body["urgency"])
    return 201, STORE.create_todo(data)


def h_patch_todo(m, query, body):
    body = require_obj(body)
    check_unknown(body, {"label", "done", "due", "urgency", "important", "effort", "recurrence", "notes"})
    t = STORE.get_todo(int(m["id"]))
    updates: dict[str, Any] = {}
    if "label" in body:
        updates["label"] = v_label(body["label"])
    done = v_bool("done", body["done"]) if "done" in body else t["done"]
    if "due" in body:
        updates["due"] = v_due(body["due"])
    if "urgency" in body:
        updates["urgency"] = 1 if body["urgency"] is None else v_urgency(body["urgency"])
    if "effort" in body:
        updates["effort"] = v_effort(body["effort"])
    if "recurrence" in body:
        updates["recurrence"] = v_recurrence(body["recurrence"])
    if "important" in body:
        updates["important"] = v_bool("important", body["important"])
    if "notes" in body:
        updates["notes"] = v_notes(body["notes"])
    tz = q_tz(query)
    changes = {k: [t[k], v] for k, v in updates.items() if t[k] != v}
    t.update(updates)
    if changes:
        STORE.log(t, "updated", {"changes": changes})
    STORE.set_done(t, done, tz)
    t["updated_at"] = now_iso()
    return 200, t


def h_delete_todo(m, _q, _b):
    STORE.delete_todo(int(m["id"]))
    return 204, None


def h_toggle_todo(m, query, _b):
    return 200, STORE.toggle_todo(int(m["id"]), q_tz(query))


def h_move_todo(m, _q, body):
    body = require_obj(body)
    if "parent_id" not in body or "position" not in body:
        raise bad("parent_id and position are required")
    return 200, STORE.move_todo(
        int(m["id"]), v_opt_int("parent_id", body["parent_id"]), v_position(body["position"])
    )


def h_events(_m, query, _b):
    r = Range(query)
    kinds = (q_one(query, "kind") or ",".join(EVENT_KINDS)).split(",")
    if any(k not in EVENT_KINDS for k in kinds):
        raise bad(f"kind must be a list of {', '.join(EVENT_KINDS)}")
    todo_id, cursor = q_int(query, "todo_id"), q_int(query, "cursor")
    limit = q_int(query, "limit")
    if limit is None:
        limit = 100
    if not 1 <= limit <= 500:
        raise bad("limit must be 1-500")
    gone = STORE.cancelled() if q_bool(query, "exclude_reopened", False) else set()
    rows = [
        e
        for e in STORE.events
        if e["kind"] in kinds
        and e["id"] not in gone
        and (todo_id is None or e["todo_id"] == todo_id)
        and (r.ws is None or e["workspace_id"] in r.ws)
        and r.start <= r.day(e) <= r.end
    ]
    rows.sort(key=lambda e: (e["at"], e["id"]), reverse=True)
    if cursor is not None:
        seen = next((i for i, e in enumerate(rows) if e["id"] == cursor), None)
        if seen is None:
            raise bad("unknown cursor")
        rows = rows[seen + 1 :]
    page = rows[:limit]
    return 200, {"items": page, "next_cursor": str(page[-1]["id"]) if len(rows) > limit else None}


def h_reopen_event(m, _q, _b):
    return 200, STORE.reopen_event(int(m["id"]))


def _effort(events: list[dict]) -> int:
    return sum(e["data"]["effort"] or 0 for e in events if e["kind"] == "completed")


def _count(events: list[dict], kind: str) -> int:
    return sum(e["kind"] == kind for e in events)


def h_summary(_m, query, _b):
    r = Range(query)
    events, todos = STORE.events_in(r), STORE.todos_in(r)
    return 200, {
        "from": r.start.isoformat(),
        "to": r.end.isoformat(),
        "tz": r.tz_name,
        **{k: _count(events, k) for k in ("created", "completed", "reopened", "deleted")},
        "completed_on_time": sum(e["kind"] == "completed" and e["data"]["on_time"] for e in events),
        "effort_completed_minutes": _effort(events),
        "open_now": len(todos),
        "overdue_now": sum(bool(t["due"]) and t["due"] < r.today.isoformat() for t in todos),
        "effort_open_minutes": sum(t["effort"] or 0 for t in todos),
        "current_streak_days": STORE.streak_days(r),
    }


def h_timeseries(_m, query, _b):
    r = Range(query)
    bucket = q_one(query, "bucket") or "day"

    def start_of(d: date) -> date:
        if bucket == "day":
            return d
        return d - timedelta(days=d.weekday()) if bucket == "week" else d.replace(day=1)

    if bucket not in ("day", "week", "month"):
        raise bad("bucket must be day, week or month")
    groups: dict[date, list[dict]] = {}
    for e in STORE.events_in(r):
        groups.setdefault(start_of(r.day(e)), []).append(e)
    points, d = [], start_of(r.start)
    while d <= r.end:
        events = groups.get(d, [])
        points.append(
            {
                "start": d.isoformat(),
                "created": _count(events, "created"),
                "completed": _count(events, "completed"),
                "effort_completed_minutes": _effort(events),
            }
        )
        d = add_months(d, 1) if bucket == "month" else d + timedelta(days=1 if bucket == "day" else 7)
    return 200, {"bucket": bucket, "points": points}


def h_report_ws(_m, query, _b):
    r = Range(query)
    events, todos = STORE.events_in(r), STORE.todos_in(r)
    out = []
    for w in STORE.workspaces.values():
        if r.ws is not None and w["id"] not in r.ws:
            continue
        mine = [e for e in events if e["workspace_id"] == w["id"]]
        opened = [t for t in todos if t["workspace_id"] == w["id"]]
        out.append(
            {
                "workspace_id": w["id"],
                "label": w["label"],
                "parent_id": w["parent_id"],
                "open_now": len(opened),
                "overdue_now": sum(bool(t["due"]) and t["due"] < r.today.isoformat() for t in opened),
                "created": _count(mine, "created"),
                "completed": _count(mine, "completed"),
                "effort_completed_minutes": _effort(mine),
            }
        )
    return 200, out


def h_overdue(_m, query, _b):
    r = Range(query)
    rows = [
        {"todo": t, "days_overdue": (r.today - date.fromisoformat(t["due"])).days}
        for t in STORE.todos_in(r)
        if t["due"] and t["due"] < r.today.isoformat()
    ]
    return 200, sorted(rows, key=lambda x: -x["days_overdue"])


def h_recurring(_m, query, _b):
    r = Range(query)
    gone = STORE.cancelled()
    out = []
    for t in STORE.todos_in(r):
        if not t["recurrence"]:
            continue
        every = [e for e in STORE.events if e["todo_id"] == t["id"] and e["kind"] == "completed" and e["id"] not in gone]
        inside = [e for e in every if r.start <= r.day(e) <= r.end]
        streak = 0
        for e in reversed(every):
            if not e["data"]["on_time"]:
                break
            streak += 1
        out.append(
            {
                "todo_id": t["id"],
                "label": t["label"],
                "workspace_id": t["workspace_id"],
                "recurrence": t["recurrence"],
                "completions": len(inside),
                "on_time": sum(e["data"]["on_time"] for e in inside),
                "last_completed_at": every[-1]["at"] if every else None,
                "current_streak": streak,
            }
        )
    return 200, out


ROUTES: list[tuple[str, re.Pattern[str], Any]] = [
    ("GET", re.compile(r"^/workspaces$"), h_list_ws),
    ("POST", re.compile(r"^/workspaces$"), h_create_ws),
    ("PATCH", re.compile(r"^/workspaces/(?P<id>\d+)$"), h_patch_ws),
    ("DELETE", re.compile(r"^/workspaces/(?P<id>\d+)$"), h_delete_ws),
    ("POST", re.compile(r"^/workspaces/(?P<id>\d+)/move$"), h_move_ws),
    ("GET", re.compile(r"^/workspaces/(?P<id>\d+)/todos$"), h_list_todos),
    ("GET", re.compile(r"^/todos$"), h_all_todos),
    ("POST", re.compile(r"^/todos$"), h_create_todo),
    ("PATCH", re.compile(r"^/todos/(?P<id>\d+)$"), h_patch_todo),
    ("DELETE", re.compile(r"^/todos/(?P<id>\d+)$"), h_delete_todo),
    ("POST", re.compile(r"^/todos/(?P<id>\d+)/toggle$"), h_toggle_todo),
    ("POST", re.compile(r"^/todos/(?P<id>\d+)/move$"), h_move_todo),
    ("GET", re.compile(r"^/events$"), h_events),
    ("POST", re.compile(r"^/events/(?P<id>\d+)/reopen$"), h_reopen_event),
    ("GET", re.compile(r"^/reports/summary$"), h_summary),
    ("GET", re.compile(r"^/reports/timeseries$"), h_timeseries),
    ("GET", re.compile(r"^/reports/workspaces$"), h_report_ws),
    ("GET", re.compile(r"^/reports/overdue$"), h_overdue),
    ("GET", re.compile(r"^/reports/recurring$"), h_recurring),
]


class Handler(BaseHTTPRequestHandler):
    server_version = "todo-mock/0.1"
    quiet = False

    def log_message(self, fmt: str, *args: Any) -> None:
        if not self.quiet:
            super().log_message(fmt, *args)

    def _cors(self) -> None:
        origin = self.headers.get("Origin")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "600")

    def _send(self, status: int, payload: Any) -> None:
        body = b"" if payload is None else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self._cors()
        if payload is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _error(self, status: int, code: str, message: str) -> None:
        self._send(status, {"error": {"code": code, "message": message}})

    def do_OPTIONS(self) -> None:  # CORS preflight
        self.send_response(HTTPStatus.NO_CONTENT)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _dispatch(self, method: str) -> None:
        url = urlparse(self.path)
        path = url.path.rstrip("/") or "/"
        if not path.startswith(API_PREFIX):
            return self._error(404, "not_found", f"no route for {path}")
        sub = path[len(API_PREFIX):] or "/"
        query = parse_qs(url.query)

        body: Any = None
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return self._error(400, "invalid_request", "body is not valid JSON")
        elif method in ("POST", "PATCH"):
            body = {}

        path_matched = False
        for m_name, pattern, handler in ROUTES:
            match = pattern.match(sub)
            if not match:
                continue
            path_matched = True
            if m_name != method:
                continue
            try:
                with STORE.lock:
                    status, payload = handler(match.groupdict(), query, body)
            except HttpError as e:
                return self._error(e.status, e.code, e.message)
            except Exception as e:  # pragma: no cover - dev tool
                return self._error(500, "internal", f"{type(e).__name__}: {e}")
            return self._send(status, payload)
        if path_matched:
            return self._error(405, "invalid_request", f"method {method} not allowed on {sub}")
        return self._error(404, "not_found", f"no route for {path}")

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")


def main() -> None:
    parser = argparse.ArgumentParser(description="Dev-only in-memory mock of the todo REST API.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--empty", action="store_true", help="start with no seed data")
    parser.add_argument("--quiet", action="store_true", help="no request logging")
    args = parser.parse_args()

    if not args.empty:
        STORE.seed()
    Handler.quiet = args.quiet
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"todo mock API (dev only) on http://{args.host}:{args.port}{API_PREFIX}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
