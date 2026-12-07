"""The PyPI page documents every setting and its example runs."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient
from nasim_api.config import Settings

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
PYTHON_BLOCKS = re.findall(r"```python\n(.*?)```", README, re.S)


def test_every_setting_is_documented() -> None:
    documented = set(re.findall(r"`(NASIM_[A-Z_]+)`", README))
    expected = {f"NASIM_{name.upper()}" for name in Settings.model_fields}
    expected |= {"NASIM_HOST", "NASIM_PORT"}
    assert expected <= documented, f"undocumented settings: {sorted(expected - documented)}"


def test_embedding_example_builds_a_working_headless_app() -> None:
    namespace: dict[str, object] = {}
    exec(compile(PYTHON_BLOCKS[0], "README.md", "exec"), namespace)
    client = TestClient(namespace["app"])
    assert client.get("/healthz").json()["status"] == "ok"
    card = client.get("/")
    assert card.status_code == 200
    assert card.headers["content-type"].startswith("application/json")
