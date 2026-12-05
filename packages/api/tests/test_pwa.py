"""Tests for the PWA static frontend served by the app."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from nasim_api import build_app


class TestPwaMounted:
    def test_root_serves_persian_rtl_shell(self, client: TestClient) -> None:
        resp = client.get("/")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]
        html = resp.text
        assert 'lang="fa"' in html and 'dir="rtl"' in html
        assert "نسیم" in html
        assert "/manifest.webmanifest" in html
        assert "/assets/js/app.js" in html

    def test_manifest_is_valid_rtl_pwa(self, client: TestClient) -> None:
        resp = client.get("/manifest.webmanifest")
        assert resp.status_code == 200
        manifest = json.loads(resp.text)
        assert manifest["dir"] == "rtl"
        assert manifest["lang"] == "fa"
        assert manifest["display"] == "standalone"
        assert len(manifest["icons"]) == 3

    def test_service_worker_caches_shell_and_data(self, client: TestClient) -> None:
        resp = client.get("/sw.js")
        assert resp.status_code == 200
        body = resp.text
        assert "nasim-shell" in body
        assert "/v1/" in body  # network-first data strategy

    def test_static_assets_exist(self, client: TestClient) -> None:
        for path, content_type in (
            ("/assets/css/app.css", "text/css"),
            ("/assets/js/app.js", "javascript"),
            ("/assets/js/sync.js", "javascript"),
            ("/assets/icons/icon-192.png", "image/png"),
            ("/assets/icons/icon-512.png", "image/png"),
            ("/assets/icons/icon-maskable-512.png", "image/png"),
            ("/assets/icons/favicon.svg", "image/svg"),
            ("/assets/fonts/Vazirmatn-Regular.woff2", "font"),
            ("/assets/fonts/Vazirmatn-Bold.woff2", "font"),
        ):
            resp = client.get(path)
            assert resp.status_code == 200, path
            assert content_type in resp.headers["content-type"], path

    def test_about_still_json_when_pwa_mounted(self, client: TestClient) -> None:
        resp = client.get("/about")
        assert resp.status_code == 200
        assert "NASIM API" in resp.json()["نام"]


class TestHeadlessMode:
    def test_headless_serves_card_at_root(self) -> None:
        from nasim_api.config import Settings

        client = TestClient(build_app(Settings(_env_file=None, frontend_dir="")))
        resp = client.get("/")
        assert resp.status_code == 200
        assert "NASIM API" in resp.json()["نام"]
