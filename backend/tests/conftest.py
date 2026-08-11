from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

# Ensure snapshot mode unless a test opts into a live key
os.environ.pop("TENNIS_API_KEY", None)

from app.api_tennis_client import clear_cache  # noqa: E402
from app.config import clear_settings_cache  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_live_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TENNIS_API_KEY", raising=False)
    clear_settings_cache()
    clear_cache()
    yield
    clear_settings_cache()
    clear_cache()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def live_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TENNIS_API_KEY", "test-key")
    clear_settings_cache()
