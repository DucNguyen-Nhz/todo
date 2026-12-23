# Todo backend

Django REST API for the web and terminal clients. The contract is [`../API.md`](../API.md).

## Use the app on one computer

`../start.command` (macOS, Linux) or `../start.bat` (Windows) runs web page and API together on
http://localhost:8000, with SQLite. It first checks that the computer can run the app, and offers to install
[uv](https://docs.astral.sh/uv) if it is missing; `--check` only checks. It needs a built web app
(`npm run build` in `../web`). `../package.sh` makes `build/todo-app.zip` for another computer, web app included.

Data is kept outside the app folder: `~/Library/Application Support/todo` (macOS), `~/.local/share/todo` (Linux),
`%APPDATA%\todo` (Windows). Set `TODO_DATA_DIR` to change it.

## Run for development

With MySQL in Docker (settings come from `.env`):

```sh
docker compose up -d --wait
uv run manage.py migrate
uv run manage.py runserver        # http://localhost:8000/api/v1
```

Without a database server, everything in `db.sqlite3`:

```sh
export DB_ENGINE=sqlite
uv run manage.py migrate
uv run manage.py runserver
```

Then start a client: `npm run dev` in `../web`, or the app in `../tui`.

There are no user accounts: anyone who can reach the server can read and change everything. Keep it on localhost.

## Settings (`.env` or environment)

| name | meaning |
|---|---|
| `DJANGO_SECRET_KEY` | required |
| `ENV` | `dev` (default) turns on debug mode; use `prod` elsewhere |
| `ALLOWED_HOSTS` | comma-separated host names; required when `ENV=prod` |
| `DB_ENGINE` | `mysql` (default) or `sqlite` |
| `DB_NAME` `DB_USER` `DB_PASS` `DB_HOST` `DB_PORT` | MySQL |
| `SQLITE_PATH` | default `db.sqlite3` |

## Code

- `api/views`: HTTP only: reads parameters and bodies, calls `domain`
- `api/domain`: the rules: tree order, recurrence, event log, reports
- `api/serializers`: JSON shapes and validation
- `api/models`: tables. A todo is a `Task`; `TaskEvent` is append-only
- `core/errors.py`: the error format

## Test

```sh
uv run manage.py test                    # needs MySQL rights to create a test database
DB_ENGINE=sqlite uv run manage.py test   # needs nothing
```
