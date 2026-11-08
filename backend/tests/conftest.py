import os
import tempfile
from pathlib import Path

# Safety net, set before anything imports app.main: the module-level `app` must never
# point at the development database while tests run.
os.environ["VOCABKASTEN_DATABASE_PATH"] = str(Path(tempfile.mkdtemp()) / "import-guard.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

ALLOWED_ORIGIN = "http://localhost:8080"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(database_path=tmp_path / "test.db", cors_origins=[ALLOWED_ORIGIN])


@pytest.fixture
def client(settings: Settings):
    # The context manager runs the app's startup, so the temporary database is created.
    with TestClient(create_app(settings)) as test_client:
        yield test_client
