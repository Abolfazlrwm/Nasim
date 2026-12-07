"""The PyPI page is documentation people copy: its examples must run."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
BLOCKS = re.findall(r"```python\n(.*?)```", README, re.S)
# Blocks that construct live providers call Open-Meteo; they run only in the
# opt-in integration suite, but their imports are always checked.
LIVE = [block for block in BLOCKS if "open_meteo" in block]
OFFLINE = [block for block in BLOCKS if block not in LIVE]


def _imports(block: str) -> str:
    return "\n".join(line for line in block.splitlines() if line.startswith(("from ", "import ")))


def test_readme_has_offline_and_live_examples() -> None:
    assert OFFLINE and LIVE


@pytest.mark.parametrize("block", OFFLINE, ids=lambda block: block.splitlines()[0])
def test_offline_examples_run(block: str, capsys: pytest.CaptureFixture[str]) -> None:
    exec(compile(block, "README.md", "exec"), {"__name__": "__readme__"})
    output = capsys.readouterr().out
    assert "تهران" in output
    assert "1404 1 1 ۱۴۰۴" in output


@pytest.mark.parametrize("block", LIVE, ids=lambda block: block.splitlines()[0])
def test_live_examples_compile_and_import(block: str) -> None:
    compile(block, "README.md", "exec")
    exec(compile(_imports(block), "README.md imports", "exec"), {})


@pytest.mark.integration
@pytest.mark.parametrize("block", LIVE, ids=lambda block: block.splitlines()[0])
def test_live_examples_run_against_open_meteo(block: str) -> None:
    exec(compile(block, "README.md", "exec"), {"__name__": "__readme__"})
