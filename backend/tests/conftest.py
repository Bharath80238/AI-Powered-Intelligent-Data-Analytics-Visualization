import os
import tempfile
from pathlib import Path

import pytest

# Configure isolated test environment BEFORE importing app modules
_tmp_dir = tempfile.mkdtemp(prefix="datamind_test_")
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'test_datamind.db'}"
os.environ["STORAGE_DIR"] = str(Path(_tmp_dir) / "storage")
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.database.session import init_db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    init_db()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
