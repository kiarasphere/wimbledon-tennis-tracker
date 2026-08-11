from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import data_source
from app.main import app


@pytest.fixture(autouse=True)
def _reset_data_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep route tests on the static snapshot; clear any live cache."""
    monkeypatch.setenv("TENNIS_DATA_SOURCE", "snapshot")
    data_source.clear_live_cache()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
