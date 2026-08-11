from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from app import observability


def test_service_name_defaults_to_tennis_tracker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DD_SERVICE", raising=False)
    assert observability.service_name() == "tennis-tracker"


def test_service_name_reads_dd_service(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DD_SERVICE", "tennis-tracker")
    assert observability.service_name() == "tennis-tracker"


def test_env_tag_defaults_to_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DD_ENV", raising=False)
    assert observability.env_name() == "dev"


def test_json_log_formatter_includes_service_and_status() -> None:
    formatter = observability.DatadogJSONFormatter()
    record = logging.LogRecord(
        name="app.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="boom",
        args=(),
        exc_info=None,
    )
    payload: dict[str, Any] = json.loads(formatter.format(record))

    assert payload["message"] == "boom"
    assert payload["status"] == "error"
    assert payload["service"] == observability.service_name()
    assert payload["logger"]["name"] == "app.test"


def test_init_observability_is_idempotent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DD_TRACE_ENABLED", "false")
    observability.init_observability()
    observability.init_observability()


def test_tracing_config_uses_http_request_span_name(monkeypatch: pytest.MonkeyPatch) -> None:
    """Dashboard panels query trace.http.request.* — span name must match."""
    monkeypatch.setenv("DD_TRACE_ENABLED", "true")
    monkeypatch.setenv("DD_SERVICE", "tennis-tracker")
    observability._initialized = False
    observability._configure_tracing()

    from ddtrace import config

    assert config.fastapi["request_span_name"] == "http.request"
    assert config.fastapi["service_name"] == "tennis-tracker"
    assert config.starlette["request_span_name"] == "http.request"


def test_http_error_is_logged_as_error(client, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR, logger="app.observability"):
        res = client.get("/api/players/9999/season")

    assert res.status_code == 404
    assert any("HTTP 404" in message for message in caplog.messages)
