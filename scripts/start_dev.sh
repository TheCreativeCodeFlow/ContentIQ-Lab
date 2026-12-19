#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT_DIR/data/logs"

echo "1. Starting isolated PostgreSQL 16 cluster (127.0.0.1:5434)..."
"$ROOT_DIR/infrastructure/postgres/start_local_pg.sh"

echo "2. Applying Alembic migrations..."
(cd "$ROOT_DIR/apps/api" && .venv/bin/alembic upgrade head)

echo "3. Starting FastAPI backend on http://127.0.0.1:8000 ..."
if [ -f "$ROOT_DIR/data/logs/api.pid" ] && kill -0 "$(cat "$ROOT_DIR/data/logs/api.pid")" 2>/dev/null; then
  echo "   FastAPI already running (PID $(cat "$ROOT_DIR/data/logs/api.pid"))"
else
  (
    cd "$ROOT_DIR/apps/api"
    nohup .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 \
      >> "$ROOT_DIR/data/logs/api_stdout.log" 2>&1 &
    echo $! > "$ROOT_DIR/data/logs/api.pid"
  )
fi

echo "4. Starting background technical analysis worker..."
if [ -f "$ROOT_DIR/data/logs/worker.pid" ] && kill -0 "$(cat "$ROOT_DIR/data/logs/worker.pid")" 2>/dev/null; then
  echo "   Worker already running (PID $(cat "$ROOT_DIR/data/logs/worker.pid"))"
else
  (
    cd "$ROOT_DIR/apps/api"
    nohup .venv/bin/python -m app.worker \
      >> "$ROOT_DIR/data/logs/worker_stdout.log" 2>&1 &
    echo $! > "$ROOT_DIR/data/logs/worker.pid"
  )
fi

echo "5. Starting Next.js frontend on http://127.0.0.1:3001 ..."
if [ -f "$ROOT_DIR/data/logs/web.pid" ] && kill -0 "$(cat "$ROOT_DIR/data/logs/web.pid")" 2>/dev/null; then
  echo "   Next.js already running (PID $(cat "$ROOT_DIR/data/logs/web.pid"))"
else
  (
    cd "$ROOT_DIR/apps/web"
    nohup ./node_modules/.bin/next start -H 127.0.0.1 -p 3001 \
      >> "$ROOT_DIR/data/logs/web_stdout.log" 2>&1 &
    echo $! > "$ROOT_DIR/data/logs/web.pid"
  )
fi

for i in $(seq 1 30); do
  if curl -fsS --noproxy '*' http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1 && \
     curl -fsS --noproxy '*' http://127.0.0.1:3001/ >/dev/null 2>&1; then
    echo "ContentIQ Lab ready:"
    echo "  Frontend: http://127.0.0.1:3001"
    echo "  Backend:  http://127.0.0.1:8000"
    echo "  API Docs: http://127.0.0.1:8000/docs"
    echo "  Health:   http://127.0.0.1:8000/api/v1/health"
    exit 0
  fi
  sleep 1
done

echo "Timed out waiting for services. Check data/logs/*.log"
exit 1
