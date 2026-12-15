#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PG_DATA="$ROOT_DIR/data/postgres/pgdata"
PG_BIN_DIR="$(dirname "$(command -v postgres)")"

if [ -f "$PG_DATA/postmaster.pid" ]; then
  "$PG_BIN_DIR/pg_ctl" -D "$PG_DATA" stop -m fast
fi
