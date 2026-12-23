# Todo REST API contract (v1)

Source of truth for the backend. Both clients (`tui/`, `web/`) and the dev mock (`mock/server.py`) follow this file.

- Base URL: `/api/v1` (dev default `http://localhost:8000/api/v1`)
- JSON in/out, `Content-Type: application/json`, UTF-8
- Datetimes: ISO-8601 UTC strings (`2026-12-13T10:20:00Z`). Due dates: ISO date `YYYY-MM-DD` (no time).
- IDs: integers.
- Errors: non-2xx with body `{"error": {"code": "<snake_case>", "message": "<human text>"}}`
  - `400 invalid_request` (bad JSON / field), `404 not_found`, `409 conflict` (e.g. move would create a cycle), `500 internal`
- CORS: backend should allow the web dev origin (`http://localhost:5173`) or the web app uses the Vite proxy.

## Models

### Workspace
| field | type | notes |
|---|---|---|
| `id` | int | read-only |
| `label` | string | required, non-empty, at most 255 characters |
| `parent_id` | int \| null | parent workspace; null = top level |
| `icon` | string \| null | one of `home` `heart` `code` `people` `star` `book` `cart` `folder`; null = client default |
| `position` | int | order among siblings, 0-based |
| `created_at` | datetime | read-only |

### Todo
| field | type | notes |
|---|---|---|
| `id` | int | read-only |
| `workspace_id` | int | required on create |
| `parent_id` | int \| null | parent todo (subtask); must be in same workspace |
| `label` | string | required, non-empty, at most 500 characters |
| `done` | bool | default false |
| `due` | date \| null | `YYYY-MM-DD` |
| `urgency` | int 1–4 | default 1; shown as 1 Low, 2 Medium, 3 High, 4 Critical |
| `important` | bool | default false; the star in the matrix |
| `effort` | int \| null | minutes (clients display `30m`, `1h`, `1h30m`) |
| `recurrence` | string \| null | `^\d+[dwmy]$` e.g. `1d`, `2w`, `1m`, `1y`; above zero, at most 10 characters |
| `notes` | string | default `""`; free text |
| `completed_at` | datetime \| null | read-only; set when `done` becomes true, cleared when reopened. Recurring todos keep it null (their completions live only in events) |
| `position` | int | order among siblings, 0-based |
| `created_at` | datetime | read-only |
| `updated_at` | datetime | read-only |

## Endpoints

### Workspaces
| method | path | body | returns |
|---|---|---|---|
| GET | `/workspaces` | – | `200 Workspace[]` (flat, all; clients build tree via `parent_id`, order by `position`) |
| POST | `/workspaces` | `{label, parent_id?, icon?}` | `201 Workspace` (appended as last sibling) |
| PATCH | `/workspaces/{id}` | any of `{label, icon}` | `200 Workspace` |
| DELETE | `/workspaces/{id}` | – | `204`; cascades child workspaces and all their todos |
| POST | `/workspaces/{id}/move` | `{parent_id, position}` | `200 Workspace`; siblings renumbered; `409` if cycle |

### Todos
| method | path | body | returns |
|---|---|---|---|
| GET | `/workspaces/{id}/todos` | query `sort`, `q`, `done_since` | `200 Todo[]` flat |
| GET | `/todos` | query `done` (`true` \| `false`, default both) | `200 Todo[]` across all workspaces, by `due` (nulls last), then `urgency` high→low |
| POST | `/todos` | `{workspace_id, label, parent_id?, due?, urgency?, important?, effort?, recurrence?, notes?}` | `201 Todo` (appended as last sibling) |
| PATCH | `/todos/{id}` | any of `{label, done, due, urgency, important, effort, recurrence, notes}` (null clears) | `200 Todo` |
| DELETE | `/todos/{id}` | – | `204`; cascades subtasks |
| POST | `/todos/{id}/toggle` | – | `200 Todo` (see recurrence rule) |
| POST | `/todos/{id}/move` | `{parent_id, position}` | `200 Todo`; siblings renumbered; `409` if cycle or other workspace |

`GET /workspaces/{id}/todos` query:
- `sort` = `position` (default) \| `due` \| `urgency` \| `label` \| `created`. Sort applies among siblings; `due` nulls last; `urgency` high→low.
- `q` = case-insensitive substring on `label`. Result includes matching todos **plus their ancestors** so the tree stays valid.
- `done_since` = datetime. Leaves out every top-level todo whose whole tree is done and was completed before it. Both clients send local midnight, so finished todos leave the list after midnight and live in the tracker. Subtasks always stay with their parent. Positions are not renumbered, so they may have gaps.

### Toggle + recurrence rule
`POST /todos/{id}/toggle`:
- `done=true` → `false`: set `done=false`.
- `done=false` and `recurrence` null: set `done=true`.
- `done=false` and `recurrence` set: keep `done=false`, advance `due` by the interval (from current `due`, or today if null) until it is after today. Response is the updated todo.

`toggle` and `PATCH /todos/{id}` accept the query parameter `tz` (see report parameters, default `UTC`). It decides what "today" is, for the recurrence rule and for `on_time`.

## Events and reports

The todo table alone loses history: toggling only flips `done`, and completing a recurring todo just moves `due` forward. Reports use an append-only event log written by the backend.

### TodoEvent
Append-only. Written by the backend in the same transaction as the change that caused it. Never updated or deleted, and not cascaded when a todo or workspace is deleted, so `label` and `workspace_id` are snapshotted onto the event.

| field | type | notes |
|---|---|---|
| `id` | int | |
| `todo_id` | int | may point to a deleted todo |
| `workspace_id` | int | snapshot at event time |
| `label` | string | snapshot at event time |
| `kind` | enum | see below |
| `at` | datetime | server time, UTC |
| `data` | object | kind-specific, below |

| kind | when | `data` |
|---|---|---|
| `created` | `POST /todos` | `{parent_id, due, urgency, effort, recurrence}` |
| `completed` | toggle or PATCH sets done; also each recurring completion | `{due, effort, on_time, recurring, next_due, recurrence, parent_label}` — `recurrence` and `parent_label` are snapshots (or null); `on_time` = completed on or before `due` (true if no due); `next_due` only when recurring |
| `reopened` | done → false, or `POST /events/{id}/reopen` | `{event_id}` — the `completed` event it cancels |
| `updated` | PATCH of label/due/urgency/important/effort/recurrence/notes | `{changes: {field: [old, new]}}` |
| `moved` | `/move`, incl. other parent | `{from: {parent_id, position}, to: {parent_id, position}}` |
| `deleted` | `DELETE /todos/{id}`, one event per removed todo incl. cascaded subtasks and workspace deletes | `{cascade_from: todo_id \| workspace_id \| null}` |

A cancelled completion no longer counts anywhere: every `completed`, on-time, effort, streak and per-bucket figure below leaves it out.

Table: `api_taskevent` in `backend/`, indexed on `(workspace_id, at)`, `(todo_id, at)` and `(kind, at)`. No foreign keys, on purpose.

### Common report query parameters
| param | meaning |
|---|---|
| `from`, `to` | `YYYY-MM-DD`, inclusive, interpreted in `tz`. Default: last 30 days ending today. |
| `tz` | IANA zone for day boundaries and buckets, e.g. `Asia/Ho_Chi_Minh`, or a fixed offset such as `+07:00`. Default `UTC`. |
| `workspace_id` | optional; limit to one workspace |
| `include_children` | default `true`; include child workspaces of `workspace_id` |

Workspaces are matched by the event's snapshot `workspace_id`, so a todo moved between workspaces counts where it was when each event happened.

### Endpoints
| method | path | extra query | returns |
|---|---|---|---|
| GET | `/events` | `todo_id`, `kind` (comma list), `exclude_reopened` (`true` leaves out cancelled completions), `limit` (default 100, max 500), `cursor` | `200 {items: TodoEvent[], next_cursor: string \| null}`, newest first |
| POST | `/events/{id}/reopen` | – | `200 Todo`; undoes a `completed` event. Sets `done=false`; a recurring todo gets its old `due` back. `404` if the event or todo is gone, `409` if it is not an active completion |
| GET | `/reports/summary` | – | `200 Summary` |
| GET | `/reports/timeseries` | `bucket` = `day` \| `week` \| `month` (default `day`; weeks start Monday) | `200 {bucket, points: Point[]}` (every bucket in range present, zeros included) |
| GET | `/reports/workspaces` | – | `200 WorkspaceRow[]`, one per workspace in scope |
| GET | `/reports/overdue` | – (ignores `from`/`to`; as of now) | `200 OverdueRow[]` sorted by `days_overdue` desc |
| GET | `/reports/recurring` | – | `200 RecurringRow[]` |

Shapes:
```
Summary {
  from, to, tz,
  created: int, completed: int, reopened: int, deleted: int,   // event counts in range
  completed_on_time: int,                                       // completed with on_time = true
  effort_completed_minutes: int,                                // sum of data.effort on completed events
  open_now: int, overdue_now: int, effort_open_minutes: int,    // current state, ignores range
  current_streak_days: int                                      // days in a row with a completion, up to today (or yesterday if none yet today); ignores range
}
Point { start: date, created: int, completed: int, effort_completed_minutes: int }
WorkspaceRow { workspace_id, label, parent_id, open_now, overdue_now, created, completed, effort_completed_minutes }
OverdueRow { todo: Todo, days_overdue: int }
RecurringRow {
  todo_id, label, workspace_id, recurrence,
  completions: int, on_time: int,          // in range
  last_completed_at: datetime | null,
  current_streak: int                      // consecutive on-time completions, newest backwards, all time
}
```

Errors as elsewhere: `400 invalid_request` for bad dates, `from > to`, unknown `tz`, unknown `bucket`; `404` for unknown `workspace_id`.

Live dashboard (later, optional): `GET /events/stream` as server-sent events pushing new `TodoEvent`s. Not needed for reports; plain REST is enough.

## Shared UI conventions (both clients)

### Date groups
Web list and board group open todos by `due`: Overdue (before today), Today, Next 7 days (today + 1 to 7), Later (after that, or no date). The list groups whole trees by their top-level todo; the board shows every open todo as its own card.

Dragging a board card to another column sets `due`: Today = today, Next 7 days = tomorrow, Later = no date. Overdue takes no drops.

### Recurring todos completed today
Completing a recurring todo moves `due` ahead and leaves it open, so on its own the row would look untouched. Both clients therefore show it ticked while it has an active `completed` event from today with `recurring: true` and its `due` is after today. Toggling a ticked one calls `POST /events/{id}/reopen` instead of `/toggle`, which undoes today's completion rather than completing the next date as well.

### Priority matrix
Open todos of the workspace, subtasks included. **Urgent** = due within 3 days (overdue included) or urgency High and above. **Important** = the `important` flag.

| | urgent | not urgent |
|---|---|---|
| important | Do now | Schedule |
| not important | Quick wins | Drop |

Dropping a card on another box sets `important`, and raises urgency to High or lowers it to Medium when needed. The due date never changes, so a todo due within 3 days stays urgent.

### Keymap (NORMAL mode)
| key | action |
|---|---|
| `j` / `k` (↓/↑) | move cursor |
| `g` / `G` | top / bottom |
| `h` / `l` | collapse / expand (workspace pane: `l`/`enter` opens workspace) |
| `z` | toggle fold |
| `tab` | switch pane |
| `a` / `A` | add sibling / add child |
| `x` | delete (confirm `y`/`n`; mention subtask count) |
| `space` / `c` | toggle done |
| `+` / `-` | urgency up / down |
| `J` / `K` | move item down / up |
| `>` / `<` | indent / dedent |
| `i` `d` `e` `r` | edit label / due / effort / recurrence (INSERT mode; `enter` save, `esc` cancel) |
| `/` | search (SEARCH mode; `enter` keep filter, `esc` clear) |
| `s` | cycle sort: position → due → urgency → label → created |
| `m` | toggle important (matrix) |
| `u` | TUI log: reopen the selected entry; web: reopen the last todo finished today |
| `t` / `w` | change time range / workspace scope (TUI log) |
| `1`–`4` | TUI views: list / matrix / log / summary |
| `1` `2` | web views: summary / tracker (list, board and matrix are per workspace) |
| `⌘K` / `ctrl+K` | quick search (web only) |
| `?` | help overlay |
| `q` | quit (TUI only) |

Due input accepts `YYYY-MM-DD`, `today`, `tomorrow`, `+Nd`, `+Nw`; empty clears.
Effort input accepts `30m`, `1h`, `1h30m`, or bare minutes.

Web quick add reads fields from the end of the text: `call dentist tomorrow, high priority` → due and urgency. It understands `today`, `tomorrow`, full weekday names, `+3d`, `in 2 weeks`, `YYYY-MM-DD`; `low|medium|high|critical priority`; `~30m`; `daily`, `weekly`, `monthly`, `yearly`, `every 3 days`. Whatever it recognises is shown before saving.

### Palette
bg `#1e1e2e` · outer bg `#11111b` · overlay bg `#181825` · pane border `#45475a` · focused border/title `#89b4fa` · cursor row bg `#313244` · text `#cdd6f4` · muted `#a6adc8` · dim/done `#7f849c` · urgency 1 `#a6adc8`, 2 `#f9e2af`, 3 `#fab387`, 4 `#f38ba8` · overdue `#f38ba8` + `⚠` · done ✓ `#a6e3a1` · recurrence `#94e2d5`.
Mode badge: NORMAL `#89b4fa`, INSERT `#a6e3a1`, SEARCH `#f9e2af` (text `#1e1e2e`).
Font (web): Plus Jakarta Sans.

Design canvas: https://claude.ai/artifact/JdkhZnpfmoUj67Jur7EUGK
