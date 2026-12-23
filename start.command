#!/bin/bash
# Checks this computer, then starts the app. macOS: double-click. Linux: run it in a terminal.
#
#   ./start.command            check and start
#   ./start.command --check    only check; installs nothing
#
# Other options go to serve.py (--port 8001, --no-browser).
# Written for bash 3.2, the version that comes with macOS.
set -o pipefail
cd "$(dirname "$0")/backend" || exit 1
# A double-click does not always read the shell profile that puts uv on the path.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

NEEDED_MB=500
problems=0
ok()   { echo "  ok    $1"; }
warn() { echo "  note  $1"; }
fail() { echo "  STOP  $1"; problems=$((problems + 1)); }

check_system() {
  local version major
  case "$(uname -s)" in
    Darwin)
      version=$(sw_vers -productVersion)
      major=${version%%.*}
      if [ "$major" -ge 13 ]; then ok "macOS $version"
      elif [ "$major" -ge 11 ]; then warn "macOS $version is older than 13, so it may not work"
      else fail "macOS $version is too old. Update to macOS 13 or later."; fi ;;
    Linux) ok "Linux" ;;
    *) fail "$(uname -s) is not supported. On Windows, run start.bat." ;;
  esac
  case "$(uname -m)" in
    arm64|aarch64|x86_64) ok "processor $(uname -m)" ;;
    *) fail "processor $(uname -m) is not supported. It must be 64-bit Intel, AMD or ARM." ;;
  esac
}

check_folder() {
  if [ -w . ]; then ok "app folder is writable"
  else fail "cannot write to $PWD. Move the app to your home folder."; fi
  if [ -f ../web/dist/index.html ]; then ok "web page is included"
  else fail "the web page is missing. Use todo-app.zip, or run 'npm ci' and 'npm run build' in web/."; fi
}

# Only the first start downloads anything.
check_download() {
  local free
  [ -d .venv ] && return
  free=$(df -Pk . | awk 'NR == 2 { print int($4 / 1024) }')
  if [ "${free:-0}" -ge "$NEEDED_MB" ]; then ok "disk space"
  else fail "only ${free:-0} MB free. The first start needs about $NEEDED_MB MB."; fi
  if ! command -v curl >/dev/null; then warn "curl is missing, so the internet connection was not checked"
  elif curl -sSf -o /dev/null --max-time 10 https://pypi.org/simple/pip/ 2>/dev/null; then ok "internet connection"
  else warn "cannot reach pypi.org. The first start needs the internet."; fi
}

check_uv() {
  if ! command -v uv >/dev/null; then
    warn "uv is not installed yet. Starting the app offers to install it."
  elif uv run --help 2>/dev/null | grep -q -- --no-default-groups; then
    ok "$(uv --version | cut -d' ' -f1,2)"
  else
    fail "$(uv --version) is too old. Update it with 'uv self update', or the way you installed it."
  fi
}

install_uv() {
  local answer
  echo
  echo "This app needs uv, a free tool that downloads Python and the app's packages."
  echo "Its official installer is at https://astral.sh/uv/install.sh"
  echo "It puts uv in ~/.local/bin and adds that folder to your shell profile."
  if ! command -v curl >/dev/null; then
    echo "The installer needs curl. Install curl, then start again."
    return 1
  fi
  if [ ! -t 0 ]; then
    echo "To install it:  curl -LsSf https://astral.sh/uv/install.sh | sh"
    return 1
  fi
  read -r -p "Install uv now? [y/N] " answer
  case "$answer" in
    y|Y|yes|Yes|YES) ;;
    *) echo "Nothing was installed."; return 1 ;;
  esac
  curl -LsSf https://astral.sh/uv/install.sh | sh && hash -r && command -v uv >/dev/null && return
  echo "uv was not installed. See https://docs.astral.sh/uv/getting-started/installation"
  return 1
}

check_only=no
for arg in "$@"; do
  [ "$arg" = "--check" ] && check_only=yes
done

echo "Checking this computer:"
check_system
check_folder
check_download
check_uv
if [ "$problems" -gt 0 ]; then
  echo "The app cannot start yet. Fix the lines marked STOP, then try again."
  exit 1
fi
if [ "$check_only" = yes ]; then
  echo "This computer can run the app."
  exit 0
fi
command -v uv >/dev/null || install_uv || exit 1
echo
# --frozen: exactly the tested versions. The first start downloads them, and Python if needed.
exec uv run --frozen --no-default-groups serve.py "$@"
