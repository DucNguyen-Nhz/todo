"""Async REST client for the todo API (see API.md)."""

from __future__ import annotations

import os
from datetime import date, datetime
from typing import Any
from urllib.parse import urlparse

import httpx

from ..utils.dates import local_tz
from .models import Completion, Todo, Workspace

DEFAULT_BASE_URL = "http://localhost:8000/api/v1"

_UNSET: Any = object()


class ApiError(Exception):
    """Any failure talking to the API: HTTP error body, bad response, or transport."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return self.message


def _clean(fields: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in fields.items():
        if v is _UNSET:
            continue
        out[k] = v.isoformat() if isinstance(v, date) else v
    return out


class ApiClient:
    def __init__(self, base_url: str | None = None, timeout: float = 5.0, transport: httpx.AsyncBaseTransport | None = None):
        self.base_url = (base_url or os.environ.get("TODO_API_URL") or DEFAULT_BASE_URL).rstrip("/")
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout, transport=transport)

    @property
    def host(self) -> str:
        return urlparse(self.base_url).netloc or self.base_url

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _request(self, method: str, path: str, *, json: Any = None, params: dict | None = None) -> Any:
        try:
            resp = await self._client.request(method, path, json=json, params=params)
        except httpx.TimeoutException:
            raise ApiError(0, "timeout", f"API timed out: {self.host}") from None
        except httpx.HTTPError:
            raise ApiError(0, "unreachable", f"API unreachable: {self.host}") from None
        if resp.status_code == 204:
            return None
        try:
            data = resp.json()
        except ValueError:
            data = None
        if resp.is_error:
            err = (data or {}).get("error", {}) if isinstance(data, dict) else {}
            raise ApiError(
                resp.status_code,
                err.get("code", "http_error"),
                err.get("message") or f"HTTP {resp.status_code}",
            )
        return data

    # ---- workspaces ------------------------------------------------------

    async def list_workspaces(self) -> list[Workspace]:
        return [Workspace.from_json(w) for w in await self._request("GET", "/workspaces")]

    async def create_workspace(self, label: str, parent_id: int | None = None) -> Workspace:
        body = {"label": label, "parent_id": parent_id}
        return Workspace.from_json(await self._request("POST", "/workspaces", json=body))

    async def update_workspace(self, workspace_id: int, *, label: str) -> Workspace:
        return Workspace.from_json(await self._request("PATCH", f"/workspaces/{workspace_id}", json={"label": label}))

    async def delete_workspace(self, workspace_id: int) -> None:
        await self._request("DELETE", f"/workspaces/{workspace_id}")

    async def move_workspace(self, workspace_id: int, parent_id: int | None, position: int) -> Workspace:
        body = {"parent_id": parent_id, "position": position}
        return Workspace.from_json(await self._request("POST", f"/workspaces/{workspace_id}/move", json=body))

    # ---- todos -----------------------------------------------------------

    async def list_todos(self, workspace_id: int, sort: str = "position", q: str | None = None, done_since: datetime | None = None) -> list[Todo]:
        params: dict[str, str] = {"sort": sort}
        if q:
            params["q"] = q
        if done_since:
            params["done_since"] = done_since.isoformat()
        data = await self._request("GET", f"/workspaces/{workspace_id}/todos", params=params)
        return [Todo.from_json(t) for t in data]

    async def list_open_todos(self) -> list[Todo]:
        """Open todos of every workspace, by due date (nulls last), then urgency."""
        return [Todo.from_json(t) for t in await self._request("GET", "/todos", params={"done": "false"})]

    async def create_todo(
        self,
        workspace_id: int,
        label: str,
        parent_id: int | None = None,
        *,
        due: date | None = _UNSET,
        urgency: int = _UNSET,
        effort: int | None = _UNSET,
        recurrence: str | None = _UNSET,
    ) -> Todo:
        body = _clean(
            {
                "workspace_id": workspace_id,
                "label": label,
                "parent_id": parent_id,
                "due": due,
                "urgency": urgency,
                "effort": effort,
                "recurrence": recurrence,
            }
        )
        return Todo.from_json(await self._request("POST", "/todos", json=body))

    async def update_todo(
        self,
        todo_id: int,
        *,
        label: str = _UNSET,
        done: bool = _UNSET,
        due: date | None = _UNSET,
        urgency: int = _UNSET,
        effort: int | None = _UNSET,
        recurrence: str | None = _UNSET,
        important: bool = _UNSET,
        notes: str = _UNSET,
    ) -> Todo:
        body = _clean(
            {
                "label": label,
                "done": done,
                "due": due,
                "urgency": urgency,
                "effort": effort,
                "recurrence": recurrence,
                "important": important,
                "notes": notes,
            }
        )
        return Todo.from_json(await self._request("PATCH", f"/todos/{todo_id}", json=body, params={"tz": local_tz()}))

    async def delete_todo(self, todo_id: int) -> None:
        await self._request("DELETE", f"/todos/{todo_id}")

    async def toggle_todo(self, todo_id: int) -> Todo:
        return Todo.from_json(await self._request("POST", f"/todos/{todo_id}/toggle", params={"tz": local_tz()}))

    async def move_todo(self, todo_id: int, parent_id: int | None, position: int) -> Todo:
        body = {"parent_id": parent_id, "position": position}
        return Todo.from_json(await self._request("POST", f"/todos/{todo_id}/move", json=body))

    # ---- events and reports ----------------------------------------------

    @staticmethod
    def _range(start: date, end: date | None, workspace_id: int | None) -> dict[str, Any]:
        params: dict[str, Any] = {"from": start.isoformat(), "to": (end or date.today()).isoformat(), "tz": local_tz()}
        if workspace_id is not None:
            params["workspace_id"] = workspace_id
        return params

    async def list_completions(
        self, start: date, end: date | None = None, workspace_id: int | None = None, *, cursor: str | None = None, limit: int = 100
    ) -> tuple[list[Completion], str | None]:
        """Completions newest first, and the cursor of the next page (None on the last one)."""
        params = self._range(start, end, workspace_id) | {"kind": "completed", "exclude_reopened": "true", "limit": limit}
        if cursor:
            params["cursor"] = cursor
        data = await self._request("GET", "/events", params=params)
        return [Completion.from_json(e) for e in data["items"]], data["next_cursor"]

    async def reopen(self, event_id: int) -> Todo:
        return Todo.from_json(await self._request("POST", f"/events/{event_id}/reopen"))

    async def report_summary(self, start: date, end: date | None = None, workspace_id: int | None = None) -> dict[str, Any]:
        return await self._request("GET", "/reports/summary", params=self._range(start, end, workspace_id))

    async def report_workspaces(self, start: date, end: date | None = None, workspace_id: int | None = None) -> list[dict[str, Any]]:
        return await self._request("GET", "/reports/workspaces", params=self._range(start, end, workspace_id))

    async def completed_per_day(self, start: date, end: date | None = None, workspace_id: int | None = None) -> list[tuple[date, int]]:
        data = await self._request("GET", "/reports/timeseries", params=self._range(start, end, workspace_id))
        return [(date.fromisoformat(p["start"]), int(p["completed"])) for p in data["points"]]
