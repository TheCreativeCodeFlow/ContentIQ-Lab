from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    ALLOWED_ORIGINS: str = "http://127.0.0.1:3001,http://localhost:3001"
    ALLOWED_HOSTS: str = "127.0.0.1,localhost,testserver"

    DATABASE_URL: str = "postgresql+psycopg://contentiq@127.0.0.1:5434/contentiq_lab"
    TEST_DATABASE_URL: str = "postgresql+psycopg://contentiq@127.0.0.1:5434/contentiq_lab_test"

    DATA_DIR: Path = REPO_ROOT / "data"
    MEDIA_STORAGE_DIR: Path = REPO_ROOT / "data" / "media"
    DERIVED_CACHE_DIR: Path = REPO_ROOT / "data" / "derived"
    LOG_DIR: Path = REPO_ROOT / "data" / "logs"

    MAX_UPLOAD_SIZE_BYTES: int = 524_288_000  # 500 MiB
    FFPROBE_TIMEOUT_SECONDS: int = 15
    FFMPEG_TIMEOUT_SECONDS: int = 60
    ANALYSIS_TIMEOUT_SECONDS: int = 180
    ANALYSIS_MAX_STDERR_BYTES: int = 1_048_576  # 1 MiB bounded stderr buffer
    WORKER_POLL_INTERVAL_SEC: float = 1.0
    WORKER_HEARTBEAT_INTERVAL_SEC: float = 2.0
    WORKER_STALE_TIMEOUT_SEC: int = 30
    JOB_MAX_ATTEMPTS: int = 3
    FFMPEG_BIN: str = ""
    FFPROBE_BIN: str = ""
    WHISPER_CLI_BIN: str = ""
    WHISPER_MODELS_DIR: Path = REPO_ROOT / "data" / "models" / "whisper"
    WHISPER_DEFAULT_MODEL: Literal["tiny", "base", "small"] = "small"
    WHISPER_TIMEOUT_SECONDS: int = 300
    WHISPER_MAX_STDERR_BYTES: int = 1_048_576  # 1 MiB bounded stderr buffer

    ENABLE_LIVE_API_SYNC: bool = False
    ENABLE_FORECASTING: bool = False
    BIND_MODE: Literal["loopback_only"] = "loopback_only"

    @field_validator("API_HOST")
    @classmethod
    def enforce_loopback_host(cls, v: str) -> str:
        if v not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError(
                f"Non-loopback API_HOST '{v}' is forbidden without authentication (ADR-002)."
            )
        return v

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def allowed_hosts_list(self) -> list[str]:
        return [h.strip() for h in self.ALLOWED_HOSTS.split(",") if h.strip()]

    def resolve_path(self, p: Path) -> Path:
        return p if p.is_absolute() else (REPO_ROOT / p).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
