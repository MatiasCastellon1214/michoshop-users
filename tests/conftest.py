"""Force test configuration before importing the application."""

import os
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_TEST_DB = _ROOT / "_pytest_user_service.db"

if _TEST_DB.exists():
    _TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"
os.environ["JWT_SECRET"] = (
    "pytest-jwt-secret-do-not-use-in-production-minimum-32-characters"
)

from app.core.config import get_settings

get_settings.cache_clear()

import pytest
from app.main import app
from fastapi.testclient import TestClient


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        yield c
