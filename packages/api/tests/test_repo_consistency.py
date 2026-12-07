"""Repository consistency the dashboard cannot lie about (v1.8.0).

The audit release: ``nasim_api._version.__version__`` had silently
lagged the pyproject version since early development — the /about card
and /internal/stats kept reporting an old number. These tests pin the
pairs that must never drift again, plus the service-worker precache
list against the files that actually ship.
"""

from __future__ import annotations

import pathlib
import re

import nasim_api._version as api_version
from fastapi.testclient import TestClient

import nasim

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_FRONTEND = _ROOT / "packages/api/src/nasim_api/frontend"


def _pyproject_version(package: str) -> str:
    path = (
        _ROOT / "pyproject.toml"
        if package == "root"
        else _ROOT / f"packages/{package}/pyproject.toml"
    )
    text = path.read_text(encoding="utf-8")
    match = re.search(r'^version = "([^"]+)"', text, re.M)
    assert match, f"no version line in {package} pyproject"
    return match.group(1)


class TestVersionConsistency:
    def test_api_module_version_matches_pyproject(self) -> None:
        assert api_version.__version__ == _pyproject_version("api")

    def test_core_module_version_matches_pyproject(self) -> None:
        assert nasim.__version__ == _pyproject_version("core")

    def test_every_package_module_version_matches_pyproject(self) -> None:
        import nasim_client
        import nasim_mcp
        import nasim_tgbot._version as tgbot_version

        assert nasim_mcp.__version__ == _pyproject_version("mcp")
        assert nasim_client.__version__ == _pyproject_version("client")
        assert tgbot_version.__version__ == _pyproject_version("tgbot")

    def test_about_card_reports_the_pyproject_version(self) -> None:
        client = TestClient(build_app_minimal())
        card = client.get("/about").json()
        assert card["نسخه"] == _pyproject_version("api")

    def test_root_package_version_is_the_release_version(self) -> None:
        # the meta-package moves with every release; api lags only on
        # weeks without API code changes — never ahead of it
        root = _pyproject_version("root") if (_ROOT / "pyproject.toml").exists() else None
        if root:
            assert root >= _pyproject_version("api")


class TestServiceWorkerPrecache:
    def test_every_shipped_asset_is_precached(self) -> None:
        sw = (_FRONTEND / "sw.js").read_text(encoding="utf-8")
        block = re.search(r"const SHELL_ASSETS = \[(.*?)\];", sw, re.S).group(1)
        precached = set(re.findall(r'"([^"]+)"', block))
        shipped = {
            "/" + p.relative_to(_FRONTEND).as_posix()
            for p in _FRONTEND.rglob("*")
            if p.is_file() and p.name != "sw.js"
        }
        # index.html is served — and precached — as "/"
        if "/index.html" in shipped:
            shipped.discard("/index.html")
            shipped.add("/")
        missing = sorted(shipped - precached)
        assert not missing, f"on disk but not precached: {missing}"
        phantom = sorted(precached - shipped)
        assert not phantom, f"precached but missing on disk: {phantom}"

    def test_cache_generation_bumped_with_the_list(self) -> None:
        # a changed SHELL_ASSETS list with the same cache name would
        # leave installed PWAs on the old shell forever
        sw = (_FRONTEND / "sw.js").read_text(encoding="utf-8")
        assert 'nasim-shell-v12"' in sw and 'nasim-data-v12"' in sw


def build_app_minimal():
    from nasim_api.main import build_app

    return build_app()
