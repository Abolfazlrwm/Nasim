"""Webhook + Mini App integration tests through the REAL api app.

build_app(Settings(tg_bot_token=…, tg_webhook_secret=…)) attaches the
bot router; the adapter factory is swapped for a recorder so no test
reaches a network. Unconfigured apps keep answering 404 — the honest
door that stays shut.
"""

from __future__ import annotations

import hashlib
import hmac
import time
import urllib.parse

import pytest
from fastapi.testclient import TestClient
from nasim_api.config import Settings
from nasim_api.main import build_app

TOKEN = "123456:TEST-TOKEN"
SECRET = "s3cret-path"
H = {"X-Telegram-Bot-Api-Secret-Token": SECRET}


def _signed_init_data(token: str = TOKEN, age_s: int = 0) -> str:
    """A correctly signed initData vector — built with the official scheme."""
    fields = {
        "auth_date": str(int(time.time()) - age_s),
        "query_id": "AAF",
        "user": '{"id": 555, "first_name": "آبolf", "username": "tester"}',
    }
    signed = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    digest = hmac.new(secret, signed.encode(), hashlib.sha256).hexdigest()
    return urllib.parse.urlencode({**fields, "hash": digest})


@pytest.fixture()
def recorder() -> _Recording:
    return _Recording()


@pytest.fixture()
def client(recorder: _Recording, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from nasim_tgbot import integration

    monkeypatch.setattr(integration, "_make_adapter", lambda _s: recorder)
    return TestClient(build_app(Settings(tg_bot_token=TOKEN, tg_webhook_secret=SECRET)))


class _Recording:
    def __init__(self) -> None:
        self.updates: list[dict] = []

    async def send_message(self, chat_id, text, reply_markup=None):
        self.updates.append({"chat_id": chat_id, "text": text})
        return {"ok": True}

    async def edit_message_text(self, chat_id, message_id, text):
        return {"ok": True}

    async def answer_callback_query(self, callback_query_id, text=None):
        return {"ok": True}


@pytest.fixture()
def plain_client() -> TestClient:
    """No bot config at all — every /bot route must stay a 404."""
    return TestClient(build_app(Settings()))


class TestWebhook:
    def test_unconfigured_is_404(self, plain_client: TestClient) -> None:
        response = plain_client.post(f"/bot/webhook/{SECRET}", json={}, headers=H)
        assert response.status_code == 404
        assert "بات پیام‌رسان غیرفعال است" in response.json()["detail"]["message_fa"]

    def test_wrong_path_secret_is_403(self, client: TestClient) -> None:
        response = client.post("/bot/webhook/wrong", json={}, headers=H)
        assert response.status_code == 403

    def test_wrong_header_is_403(self, client: TestClient) -> None:
        response = client.post(
            f"/bot/webhook/{SECRET}",
            json={},
            headers={"X-Telegram-Bot-Api-Secret-Token": "nope"},
        )
        assert response.status_code == 403

    def test_valid_update_flows_to_the_bot(self, client: TestClient, recorder: _Recording) -> None:
        update = {
            "update_id": 1,
            "message": {"chat": {"id": 7}, "text": "/about"},
        }
        response = client.post(f"/bot/webhook/{SECRET}", json=update, headers=H)
        assert response.status_code == 200
        assert response.json() == {"ok": True}
        # the update reached the bot core, which replied through the adapter
        assert recorder.updates, "no reply was produced for /about"


class TestMiniApp:
    def test_unconfigured_is_404(self, plain_client: TestClient) -> None:
        assert plain_client.get("/bot/miniapp").status_code == 404

    def test_page_is_served_with_the_official_sdk(self, client: TestClient) -> None:
        html = client.get("/bot/miniapp").text
        assert "telegram-web-app.js" in html
        assert 'dir="rtl"' in html
        assert "/bot/miniapp/auth" in html

    def test_valid_init_data_is_verified(self, client: TestClient) -> None:
        response = client.post("/bot/miniapp/auth", json={"init_data": _signed_init_data()})
        body = response.json()
        assert response.status_code == 200
        assert body["valid"] is True
        assert body["user"]["id"] == 555

    def test_tampered_signature_is_refused(self, client: TestClient) -> None:
        signed = _signed_init_data()
        tampered = signed[:-1] + ("1" if signed.endswith("0") else "0")
        response = client.post("/bot/miniapp/auth", json={"init_data": tampered})
        assert response.status_code == 401
        assert response.json()["valid"] is False

    def test_stale_auth_date_is_refused(self, client: TestClient) -> None:
        stale = _signed_init_data(age_s=90_000)  # >24h old
        response = client.post("/bot/miniapp/auth", json={"init_data": stale})
        assert response.status_code == 401


class TestWebhookResilience:
    def test_malformed_updates_are_rejected_before_the_bot(self, client: TestClient) -> None:
        path = f"/bot/webhook/{SECRET}"
        headers = {**H, "Content-Type": "application/json"}
        assert client.post(path, content=b"{", headers=headers).status_code == 400
        assert client.post(path, json=["not", "an", "update"], headers=H).status_code == 400

    def test_handler_failure_is_acknowledged_without_leaking_content(
        self, client: TestClient, recorder: _Recording, monkeypatch, caplog
    ) -> None:
        import logging

        async def broken(*_args, **_kwargs):
            raise RuntimeError("fixture-private-message-text")

        monkeypatch.setattr(recorder, "send_message", broken)
        update = {"update_id": 42, "message": {"chat": {"id": 7}, "text": "/about"}}
        with caplog.at_level(logging.WARNING, logger="nasim_tgbot"):
            response = client.post(f"/bot/webhook/{SECRET}", json=update, headers=H)
        assert response.status_code == 200 and response.json() == {"ok": True}
        assert "42" in caplog.text and "RuntimeError" in caplog.text
        assert "fixture-private-message-text" not in caplog.text


class TestMiniAppInput:
    @pytest.mark.parametrize(
        "body", [["list"], {"init_data": 5}, {"init_data": ""}, {"init_data": "x" * 9000}]
    )
    def test_malformed_auth_is_a_422_not_a_crash(self, client: TestClient, body) -> None:
        response = client.post("/bot/miniapp/auth", json=body)
        assert response.status_code == 422
        assert response.json()["valid"] is False

    def test_frameable_only_by_telegram_web(self, client: TestClient) -> None:
        response = client.get("/bot/miniapp")
        csp = response.headers["content-security-policy"]
        assert csp == "frame-ancestors 'self' https://web.telegram.org"
        assert "x-frame-options" not in response.headers
