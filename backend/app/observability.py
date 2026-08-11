"""Datadog APM + structured logging for service:tennis-tracker.

Tracing and log correlation are configured from environment variables.
A Datadog Agent (or compatible intake) is required to ship telemetry to US5.

Span names are set to ``http.request`` so APM emits the standard metrics the
post-deploy dashboard queries: ``trace.http.request.hits``,
``trace.http.request.errors``, and ``trace.http.request`` latency.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

SERVICE_DEFAULT = "tennis-tracker"
ENV_DEFAULT = "dev"
LOGGER_NAME = "app.observability"

_initialized = False
logger = logging.getLogger(LOGGER_NAME)


def service_name() -> str:
    return os.getenv("DD_SERVICE", SERVICE_DEFAULT)


def env_name() -> str:
    return os.getenv("DD_ENV", ENV_DEFAULT)


def version_name() -> str:
    return os.getenv("DD_VERSION", "1.0.0")


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class DatadogJSONFormatter(logging.Formatter):
    """Emit JSON logs with Datadog ``service`` / ``status`` / ``env`` fields."""

    def format(self, record: logging.LogRecord) -> str:
        status = "error" if record.levelno >= logging.ERROR else (
            "warn" if record.levelno >= logging.WARNING else "info"
        )
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message": record.getMessage(),
            "status": status,
            "service": service_name(),
            "env": env_name(),
            "version": version_name(),
            "logger": {"name": record.name, "thread_name": record.threadName},
            "dd": {
                "service": service_name(),
                "env": env_name(),
                "version": version_name(),
            },
        }
        if record.exc_info:
            payload["error"] = {
                "kind": getattr(record.exc_info[0], "__name__", "Exception"),
                "message": str(record.exc_info[1]),
                "stack": self.formatException(record.exc_info),
            }
        for key in ("http", "dd.trace_id", "dd.span_id", "trace_id", "span_id"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        return json.dumps(payload, default=str)


def _configure_logging() -> None:
    root = logging.getLogger()
    if any(isinstance(handler.formatter, DatadogJSONFormatter) for handler in root.handlers):
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(DatadogJSONFormatter())
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())

    # Correlate logs with traces when an Agent collects stdout.
    os.environ.setdefault("DD_LOGS_INJECTION", "true")
    try:
        from ddtrace import patch

        patch(logging=True)
    except Exception:  # pragma: no cover - ddtrace optional at import edge
        logger.debug("ddtrace logging patch unavailable", exc_info=True)


def _configure_tracing() -> None:
    if not _env_flag("DD_TRACE_ENABLED", True):
        return

    try:
        from ddtrace import config, patch
    except ImportError:  # pragma: no cover
        logger.warning("ddtrace is not installed; APM tracing disabled")
        return

    # Unified service tags — also set via DD_SERVICE / DD_ENV / DD_VERSION.
    os.environ.setdefault("DD_SERVICE", service_name())
    os.environ.setdefault("DD_ENV", env_name())
    os.environ.setdefault("DD_VERSION", version_name())

    # Dashboard expects trace.http.request.* (not fastapi.request).
    config.fastapi["service_name"] = service_name()
    config.fastapi["request_span_name"] = "http.request"
    config.starlette["service_name"] = service_name()
    config.starlette["request_span_name"] = "http.request"

    patch(fastapi=True, starlette=True)


def init_observability() -> None:
    """Configure Datadog tracing + JSON logging. Safe to call more than once."""
    global _initialized
    if _initialized:
        return
    _configure_tracing()
    _configure_logging()
    _initialized = True


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Emit warn/error logs tagged with service for HTTP failures."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "Unhandled exception for %s %s",
                request.method,
                request.url.path,
                extra={
                    "http": {
                        "method": request.method,
                        "url": str(request.url.path),
                    }
                },
            )
            raise

        if response.status_code >= 500:
            logger.error(
                "HTTP %s %s %s",
                response.status_code,
                request.method,
                request.url.path,
                extra={
                    "http": {
                        "method": request.method,
                        "url_details": {"path": request.url.path},
                        "status_code": response.status_code,
                    }
                },
            )
        elif response.status_code >= 400:
            # 4xx still status:error so the post-deploy log panels light up in demos.
            logger.error(
                "HTTP %s %s %s",
                response.status_code,
                request.method,
                request.url.path,
                extra={
                    "http": {
                        "method": request.method,
                        "url_details": {"path": request.url.path},
                        "status_code": response.status_code,
                    }
                },
            )
        return response
