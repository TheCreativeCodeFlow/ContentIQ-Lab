from __future__ import annotations

import os
import subprocess
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.services.media_service import resolve_ffmpeg_binaries

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://contentiq@127.0.0.1:5434/contentiq_lab_test",
)


@pytest.fixture(scope="session")
def test_settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    tmp_root = tmp_path_factory.mktemp("contentiq_test_data")
    return Settings(
        API_HOST="127.0.0.1",
        API_PORT=8000,
        ALLOWED_ORIGINS="http://127.0.0.1:3001,http://localhost:3001",
        ALLOWED_HOSTS="127.0.0.1,localhost,testserver",
        DATABASE_URL=TEST_DB_URL,
        TEST_DATABASE_URL=TEST_DB_URL,
        DATA_DIR=tmp_root,
        MEDIA_STORAGE_DIR=tmp_root / "media",
        DERIVED_CACHE_DIR=tmp_root / "derived",
        LOG_DIR=tmp_root / "logs",
    )


@pytest.fixture(scope="session")
def db_engine():
    engine = create_engine(TEST_DB_URL, pool_pre_ping=True, future=True)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine) -> Generator[Session, None, None]:
    TestingSession = sessionmaker(
        bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    with db_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE planned_tasks, weekly_plans, experiment_outcomes, "
                "experiments, recommendations, comparison_runs, "
                "metric_snapshots, import_batches, publication_revisions, "
                "publications, hook_suggestions, hook_analyses, speech_analytics, "
                "transcript_revisions, transcript_segments, transcripts, "
                "technical_observations, analysis_jobs, time_logs, "
                "edit_versions, content_projects, creator_profiles RESTART IDENTITY CASCADE"
            )
        )
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(test_settings: Settings, db_session: Session) -> Generator[TestClient, None, None]:
    app = create_app(settings_override=test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc


@pytest.fixture(scope="session")
def sample_media_dir(tmp_path_factory: pytest.TempPathFactory, test_settings: Settings) -> Path:
    media_dir = tmp_path_factory.mktemp("sample_fixtures")
    ffmpeg_bin, _ = resolve_ffmpeg_binaries(test_settings)
    assert ffmpeg_bin, "ffmpeg binary required for media test fixtures"

    mp4_path = media_dir / "sample_reel.mp4"
    mov_path = media_dir / "sample_davinci.mov"

    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=2.0:size=720x1280:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2.0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(mp4_path),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1.5:size=1080x1920:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=520:duration=1.5",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(mov_path),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    (media_dir / "empty.mp4").write_bytes(b"")
    (media_dir / "corrupt.mp4").write_bytes(b"not a real video container payload")
    (media_dir / "notes.txt").write_text("plain text", encoding="utf-8")
    return media_dir
