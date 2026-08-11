from __future__ import annotations

import pytest

from app.env import cors_origins


def test_cors_defaults_to_local_vite(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    assert cors_origins() == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_cors_origins_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "https://tennis.example.vercel.app, https://tennis.example.com",
    )
    assert cors_origins() == [
        "https://tennis.example.vercel.app",
        "https://tennis.example.com",
    ]
