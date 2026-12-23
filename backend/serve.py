"""Run the whole app on this computer: web page and API in one process, data in one SQLite file.

    uv run --no-default-groups serve.py [--port 8000] [--no-browser]
"""

import argparse
import os
import secrets
import socket
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

HOST = '127.0.0.1'  # there is no login, so this computer only


def data_dir() -> Path:
    """Where apps keep their data on this system. Outside the app folder, so updates do not touch it."""
    if sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    elif sys.platform == 'win32':
        base = Path(os.environ['APPDATA'])
    else:
        base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
    return Path(os.environ.get('TODO_DATA_DIR') or base / 'todo')


def secret_key(path: Path) -> str:
    if not path.exists():
        path.touch(mode=0o600)
        path.write_text(secrets.token_urlsafe(50))
    return path.read_text()


def is_this_app(url: str) -> bool:
    try:
        with urllib.request.urlopen(f'{url}/api/v1/workspaces', timeout=3) as response:
            return response.headers.get_content_type() == 'application/json'
    except OSError:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    url = f'http://localhost:{args.port}'

    # Connecting tells more than binding: it also finds servers that share the port.
    with socket.socket() as probe:
        taken = probe.connect_ex((HOST, args.port)) == 0
    if taken:
        if not is_this_app(url):
            sys.exit(f'Port {args.port} is used by another program. Try: --port {args.port + 1}')
        print(f'Already running: {url}')
        if not args.no_browser:
            webbrowser.open(url)
        return

    data = data_dir()
    data.mkdir(parents=True, exist_ok=True)
    # Set before Django starts, so they win over a developer's .env.
    os.environ.update(
        DJANGO_SETTINGS_MODULE='backend.settings',
        DJANGO_SECRET_KEY=secret_key(data / 'secret_key'),
        ENV='prod',
        ALLOWED_HOSTS='localhost,127.0.0.1',
        DB_ENGINE='sqlite',
        SQLITE_PATH=str(data / 'db.sqlite3'),
    )

    from django.conf import settings
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from waitress import create_server

    application = get_wsgi_application()
    if not settings.WEB_DIST.is_dir():
        sys.exit('The web app is not built. Run `npm ci` and `npm run build` in web/ first.')
    call_command('migrate', verbosity=0)
    server = create_server(application, host=HOST, port=args.port)
    print(f'todo is running: {url}\nData: {data}\nPress Ctrl+C to stop.', flush=True)
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    server.run()


if __name__ == '__main__':
    main()
