#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for name in web api; do
  pidfile="$ROOT_DIR/data/logs/${name}.pid"
  if [ -f "$pidfile" ]; then
    pid="$(cat "$pidfile")"
    if kill -0 "$pid" 2>/dev/null; then
      echo "Stopping $name (PID $pid)..."
      kill "$pid" || true
    fi
    rm -f "$pidfile"
  fi
done

echo "Stopping isolated PostgreSQL..."
"$ROOT_DIR/infrastructure/postgres/stop_local_pg.sh"
echo "ContentIQ Lab stopped cleanly."
