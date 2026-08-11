from __future__ import annotations

import os

# Disable APM export during unit tests (instrumentation code still loads).
os.environ.setdefault("DD_TRACE_ENABLED", "false")
os.environ.setdefault("DD_SERVICE", "tennis-tracker")
os.environ.setdefault("DD_ENV", "test")

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
