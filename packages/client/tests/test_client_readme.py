"""The PyPI page's examples run against the real API app, offline."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import nasim_client
from asgi import asgi_transport
from nasim_api.main import build_app

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
BLOCKS = re.findall(r"```python\n(.*?)```", README, re.S)


def test_quickstart_runs_against_the_real_api(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    app = build_app()
    real_client = nasim_client.NasimClient

    class InProcessClient(real_client):
        def __init__(self, base_url: str = "", **options: Any) -> None:
            super().__init__("http://testserver", transport=asgi_transport(app))

    monkeypatch.setattr(nasim_client, "NasimClient", InProcessClient)
    exec(compile(BLOCKS[0], "README.md quickstart", "exec"), {"__name__": "__readme__"})
    output = capsys.readouterr().out
    assert "404 city_not_found" in output
    assert "—" in output  # the drawn couplet and its reading were printed


def test_live_examples_are_valid_python() -> None:
    assert len(BLOCKS) >= 2
    for index, block in enumerate(BLOCKS[1:], start=1):
        compile(block, f"README.md block {index}", "exec")


def test_method_table_matches_the_client() -> None:
    table = README.split("## Every method", 1)[1].split("\n## ", 1)[0]
    documented = set(re.findall(r"`([a-z_]+)`", table))
    public = {
        name
        for name in dir(nasim_client.NasimClient)
        if not name.startswith("_") and callable(getattr(nasim_client.NasimClient, name))
    }
    assert documented == public
