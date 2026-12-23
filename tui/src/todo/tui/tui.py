"""Build the API client and run the TUI."""

from __future__ import annotations

import os

from ..api.client import ApiClient
from .app import TodoApp


def main() -> None:
    api = ApiClient(os.environ.get("TODO_API_URL"))
    TodoApp(api).run()


if __name__ == "__main__":
    main()
