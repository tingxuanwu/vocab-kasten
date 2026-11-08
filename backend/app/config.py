"""Settings read from environment variables."""

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

DATABASE_PATH_ENV = "VOCABKASTEN_DATABASE_PATH"
CORS_ORIGINS_ENV = "VOCABKASTEN_CORS_ORIGINS"

DEFAULT_DATABASE_PATH = BACKEND_DIR / "data" / "vocabkasten.db"
DEFAULT_CORS_ORIGINS = ("http://localhost:8080",)


def parse_origins(value: str) -> list[str]:
    """Split a comma-separated origin list, ignoring surrounding spaces and empty items."""
    return [origin.strip() for origin in value.split(",") if origin.strip()]


@dataclass(frozen=True)
class Settings:
    database_path: Path = DEFAULT_DATABASE_PATH
    cors_origins: list[str] = field(default_factory=lambda: list(DEFAULT_CORS_ORIGINS))

    @classmethod
    def from_env(cls) -> "Settings":
        db = os.environ.get(DATABASE_PATH_ENV)
        origins = os.environ.get(CORS_ORIGINS_ENV)
        return cls(
            # A relative path is resolved against backend/, so it does not depend on the shell's directory.
            database_path=BACKEND_DIR / db if db else DEFAULT_DATABASE_PATH,
            cors_origins=parse_origins(origins) if origins is not None else list(DEFAULT_CORS_ORIGINS),
        )
