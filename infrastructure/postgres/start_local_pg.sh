#!/usr/bin/env bash
set -euo pipefail

# Initializes and starts an isolated local PostgreSQL 16 cluster under ./data/postgres
# Bound strictly to 127.0.0.1:5434 so host databases and containers are never touched.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PG_DATA="$ROOT_DIR/data/postgres/pgdata"
PG_LOG="$ROOT_DIR/data/logs/postgres.log"
PG_PORT="${POSTGRES_PORT:-5434}"
PG_USER="${POSTGRES_USER:-contentiq}"
PG_DB="${POSTGRES_DB:-contentiq_lab}"
PG_TEST_DB="${POSTGRES_TEST_DB:-contentiq_lab_test}"

mkdir -p "$ROOT_DIR/data/postgres" "$ROOT_DIR/data/logs"

PG_BIN_DIR="$(dirname "$(command -v postgres)")"

if [ ! -f "$PG_DATA/PG_VERSION" ]; then
  echo "Initializing isolated PostgreSQL cluster at $PG_DATA ..."
  "$PG_BIN_DIR/initdb" -D "$PG_DATA" -U "$PG_USER" --auth=trust --encoding=UTF8 --locale=C >/dev/null
  {
    echo "listen_addresses = '127.0.0.1'"
    echo "port = $PG_PORT"
    echo "unix_socket_directories = '$ROOT_DIR/data/postgres'"
  } >> "$PG_DATA/postgresql.conf"
fi

if ! "$PG_BIN_DIR/pg_isready" -h 127.0.0.1 -p "$PG_PORT" >/dev/null 2>&1; then
  echo "Starting isolated PostgreSQL on 127.0.0.1:$PG_PORT ..."
  "$PG_BIN_DIR/pg_ctl" -D "$PG_DATA" -l "$PG_LOG" -o "-p $PG_PORT" start
fi

"$PG_BIN_DIR/psql" -h 127.0.0.1 -p "$PG_PORT" -U "$PG_USER" -d postgres -tc "SELECT 1 FROM pg_database WHERE datname = '$PG_DB'" | grep -q 1 || \
  "$PG_BIN_DIR/createdb" -h 127.0.0.1 -p "$PG_PORT" -U "$PG_USER" "$PG_DB"

"$PG_BIN_DIR/psql" -h 127.0.0.1 -p "$PG_PORT" -U "$PG_USER" -d postgres -tc "SELECT 1 FROM pg_database WHERE datname = '$PG_TEST_DB'" | grep -q 1 || \
  "$PG_BIN_DIR/createdb" -h 127.0.0.1 -p "$PG_PORT" -U "$PG_USER" "$PG_TEST_DB"

echo "PostgreSQL ready on 127.0.0.1:$PG_PORT (DBs: $PG_DB, $PG_TEST_DB)"
