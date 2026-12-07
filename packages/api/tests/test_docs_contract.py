"""The API guide and deployment pages must describe the code that ships."""

from __future__ import annotations

import importlib
import pathlib
import re

from nasim_api.config import Settings
from nasim_api.main import build_app

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_GUIDES = [
    _ROOT / "README.md",
    _ROOT / "README.fa.md",
    _ROOT / "CONTRIBUTING.md",
    *sorted((_ROOT / "docs").rglob("*.md")),
    *sorted(_ROOT.glob("packages/*/README.md")),
]


def test_every_operation_is_documented_in_the_api_guide() -> None:
    guide = (_ROOT / "docs/api.md").read_text(encoding="utf-8")
    schema = build_app(Settings(_env_file=None)).openapi()
    missing = sorted(path for path in schema["paths"] if path not in guide)
    assert not missing, f"docs/api.md does not mention: {missing}"


def test_documented_uvicorn_targets_exist() -> None:
    # docs/deploy-workers.md once told operators to run
    # ``uvicorn nasim_api.main:app``; that module has no ``app``.
    target = re.compile(r"uvicorn\s+([a-z_][\w.]*):([a-z_]\w*)")
    found = {
        (match.group(1), match.group(2), guide.relative_to(_ROOT).as_posix())
        for guide in _GUIDES
        for match in target.finditer(guide.read_text(encoding="utf-8"))
    }
    assert found, "no uvicorn commands found; the scan is broken"
    broken = [
        f"{where}: {module}:{attribute}"
        for module, attribute, where in sorted(found)
        if module.startswith("nasim") and not hasattr(importlib.import_module(module), attribute)
    ]
    assert not broken, "documented ASGI targets that do not exist:\n" + "\n".join(broken)
