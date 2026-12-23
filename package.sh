#!/bin/bash
# Builds build/todo-app.zip: everything another computer needs, with the web app already built.
set -euo pipefail
cd "$(dirname "$0")"
(cd web && { [ -d node_modules ] || npm ci; } && npm run build)
rm -rf build
mkdir -p build/todo/backend build/todo/web build/todo/tui
cp start.command start.bat build/todo/
# Named one by one, so that .env and local databases never end up in the package.
cp -R backend/{api,backend,core,manage.py,serve.py,pyproject.toml,uv.lock,.python-version,README.md} build/todo/backend/
cp -R web/dist build/todo/web/
cp -R tui/{src,tui.py,pyproject.toml,uv.lock,README.md} build/todo/tui/
find build/todo -name __pycache__ -type d -prune -exec rm -rf {} +
(cd build && zip -qr todo-app.zip todo)
echo "build/todo-app.zip"
