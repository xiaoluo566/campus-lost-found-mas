#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root/backend"
python="$root/backend/.venv/bin/python"
if [[ ! -x "$python" ]]; then
    python3 -m venv .venv
fi
"$python" -c 'import sys; sys.version_info >= (3, 12) or sys.exit("Python 3.12+ required in backend/.venv")'
"$python" -m pip install --disable-pip-version-check -r requirements.txt
"$python" ../scripts/seed_demo.py

cd "$root/frontend"
vite=node_modules/vite/bin/vite.js
installed=node_modules/.package-lock.json
[[ -f "$installed" ]] || installed=node_modules
if [[ ! -f "$vite" || package.json -nt "$installed" || package-lock.json -nt "$installed" ]]; then
    npm install
fi

# Track the servers directly so stopping this script also stops the other server.
cleanup() {
    for pid in "${api_pid:-}" "${ui_pid:-}"; do
        if [[ -n "$pid" ]]; then
            kill "$pid" 2>/dev/null || true
            wait "$pid" 2>/dev/null || true
        fi
    done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

echo "Starting http://127.0.0.1:5173 and http://127.0.0.1:8000 (Ctrl+C to stop)"
cd "$root/backend"
"$python" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
api_pid=$!
cd "$root/frontend"
node "$vite" --host 127.0.0.1 --port 5173 --strictPort &
ui_pid=$!

# macOS ships Bash 3.2, which lacks wait -n.
while kill -0 "$api_pid" 2>/dev/null && kill -0 "$ui_pid" 2>/dev/null; do
    sleep 1
done
if kill -0 "$api_pid" 2>/dev/null; then
    wait "$ui_pid"
else
    wait "$api_pid"
fi
