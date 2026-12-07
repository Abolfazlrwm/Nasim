"""The ``nasim-api`` console script: safe defaults, explicit opt-in."""

from __future__ import annotations

from typing import Any

import pytest
import uvicorn
from nasim_api.main import main


@pytest.fixture
def uvicorn_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def fake_run(app: str, **options: Any) -> None:
        calls.append({"app": app, **options})

    monkeypatch.setattr(uvicorn, "run", fake_run)
    monkeypatch.delenv("NASIM_HOST", raising=False)
    monkeypatch.delenv("NASIM_PORT", raising=False)
    return calls


def test_binds_loopback_unless_told_otherwise(uvicorn_calls: list[dict[str, Any]]) -> None:
    main()
    assert uvicorn_calls == [{"app": "nasim_api.app:app", "host": "127.0.0.1", "port": 8000}]


def test_deployments_opt_in_to_every_interface(
    uvicorn_calls: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NASIM_HOST", "0.0.0.0")
    monkeypatch.setenv("NASIM_PORT", "9000")
    main()
    assert uvicorn_calls == [{"app": "nasim_api.app:app", "host": "0.0.0.0", "port": 9000}]


def test_the_container_image_opts_in_explicitly() -> None:
    from pathlib import Path

    dockerfile = Path(__file__).resolve().parents[1] / "Dockerfile"
    assert "NASIM_HOST=0.0.0.0" in dockerfile.read_text(encoding="utf-8")
