from __future__ import annotations

import os
import subprocess
from pathlib import Path

from sqlalchemy import create_engine, inspect

API_DIR = Path(__file__).resolve().parents[1]
TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://contentiq@127.0.0.1:5434/contentiq_lab_test",
)


def test_alembic_upgrade_downgrade_cycle() -> None:
    env = os.environ.copy()
    env["ALEMBIC_DATABASE_URL"] = TEST_DB_URL
    alembic_bin = str(API_DIR / ".venv" / "bin" / "alembic")

    # Start clean -> upgrade -> inspect -> downgrade -> verify empty -> re-upgrade
    subprocess.run([alembic_bin, "downgrade", "base"], cwd=API_DIR, env=env, check=True)
    subprocess.run([alembic_bin, "upgrade", "head"], cwd=API_DIR, env=env, check=True)

    engine = create_engine(TEST_DB_URL)
    try:
        tables = set(inspect(engine).get_table_names())
        expected = {
            "creator_profiles",
            "content_projects",
            "edit_versions",
            "time_logs",
            "analysis_jobs",
            "technical_observations",
            "alembic_version",
        }
        assert expected.issubset(tables)
    finally:
        engine.dispose()

    subprocess.run([alembic_bin, "downgrade", "base"], cwd=API_DIR, env=env, check=True)
    engine = create_engine(TEST_DB_URL)
    try:
        tables_after = set(inspect(engine).get_table_names())
        assert "content_projects" not in tables_after
    finally:
        engine.dispose()

    subprocess.run([alembic_bin, "upgrade", "head"], cwd=API_DIR, env=env, check=True)
