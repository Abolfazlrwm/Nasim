"""The smoke script against a REAL uvicorn server (v1.8.0).

Not TestClient — an actual server on an ephemeral port, with the
script run as a subprocess exactly the way an operator runs it:
green deployment ⇒ exit 0; broken admin token ⇒ exit 1 with the
honest Persian refusal; garbage URL ⇒ exit 2.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "smoke_deploy.py"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _start_server(workers: str):
    """A real uvicorn worker on an ephemeral port, with its own env.

    The NASIM_* variables are set only for app CONSTRUCTION (a
    MonkeyPatch context restores them immediately after build_app) —
    raw os.environ writes here leaked into later tests and broke
    client tests that expect chat to be disabled.
    """
    import threading

    import uvicorn
    from nasim_api import deps

    deps._settings = None
    deps._chat_engine = None
    deps._city_repository = None
    from nasim_api.main import build_app

    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("NASIM_ADMIN_TOKEN", "smoke-token")
        mp.setenv("NASIM_CHAT_PROVIDER", "echo")
        mp.setenv("NASIM_WORKERS", workers)
        mp.setenv("NASIM_ENVIRONMENT", "production")  # headers are prod-only
        app = build_app()

    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = 15.0
    while not server.started and deadline > 0:
        deadline -= 0.1
        threading.Event().wait(0.1)
    if not server.started:
        pytest.fail("uvicorn did not start in 15s")
    return server, thread, f"http://127.0.0.1:{port}"


@pytest.fixture(scope="module")
def server_url():
    server, thread, url = _start_server(workers="1")
    yield url
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def multiplied_server_url():
    server, thread, url = _start_server(workers="4")
    yield url
    server.should_exit = True
    thread.join(timeout=5)


def _run(*args: str) -> subprocess.CompletedProcess:
    # Run under a Windows ANSI code page on every OS: a cp1252 stdout used
    # to crash the script's Persian output with UnicodeEncodeError.
    environment = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    return subprocess.run(
        [sys.executable, str(_SCRIPT), *args],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        env=environment,
    )


class TestGreenDeployment:
    def test_every_promise_holds_exit_zero(self, server_url: str) -> None:
        result = _run(server_url, "--admin-token", "smoke-token")
        assert result.returncode == 0, result.stdout + result.stderr
        assert "/healthz" in result.stdout
        assert "هدرهای امنیتی" in result.stdout
        assert "/v1/cities" in result.stdout
        assert "همه‌ی وعده‌ها سر جایشان است" in result.stdout
        # the stats section really ran and reported worker truth
        assert "PID" in result.stdout

    def test_advisory_is_a_warning_not_a_failure(self, multiplied_server_url: str) -> None:
        # a real second server with NASIM_WORKERS=4: the honest warning
        # appears, exit stays 0 — multiplied is visible, not broken
        result = _run(multiplied_server_url, "--admin-token", "smoke-token")
        assert result.returncode == 0, result.stdout + result.stderr
        assert "!" in result.stdout  # the warn mark


class TestBrokenThingsExitNonZero:
    def test_wrong_admin_token_is_an_honest_refusal(self, server_url: str) -> None:
        result = _run(server_url, "--admin-token", "not-the-token")
        assert result.returncode == 1
        assert "✗" in result.stdout

    def test_unreachable_host_is_a_failure(self) -> None:
        # a port nothing listens on (RFC 5737 host, refused fast)
        result = _run("http://127.0.0.1:1", "--admin-token", "x")
        assert result.returncode == 1

    def test_garbage_url_is_a_usage_error(self) -> None:
        result = _run("not a url")
        assert result.returncode == 2
