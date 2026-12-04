"""Endpoint tests: decisions and the daily brief (offline)."""

from __future__ import annotations

from fastapi.testclient import TestClient


class TestDecisions:
    def test_should_i_gives_verdict_with_reasons(self, client: TestClient) -> None:
        resp = client.get("/v1/decisions/should-i/تهران")
        assert resp.status_code == 200
        body = resp.json()
        assert body["verdict"]["label_fa"] == "بله"
        assert isinstance(body["reasons_fa"], list)

    def test_should_i_accepts_activity(self, client: TestClient) -> None:
        resp = client.get("/v1/decisions/should-i/تهران", params={"activity": "picnic"})
        assert resp.status_code == 200
        assert resp.json()["activity"]["label_fa"] == "پیک‌نیک"

    def test_what_to_wear_is_string_list(self, client: TestClient) -> None:
        resp = client.get("/v1/decisions/what-to-wear/تهران")
        assert resp.status_code == 200
        assert all(isinstance(item, str) for item in resp.json())

    def test_compare_picks_winner(self, client: TestClient) -> None:
        resp = client.get("/v1/decisions/compare", params={"a": "تهران", "b": "شیراز"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["temperature_delta_c"] == -8.0
        assert body["aqi_delta"] == 42 - 150
        assert body["better_city_fa"] == "تهران"

    def test_compare_rejects_same_city(self, client: TestClient) -> None:
        resp = client.get("/v1/decisions/compare", params={"a": "تهران", "b": " تهران "})
        assert resp.status_code == 400
        assert "متفاوت" in resp.json()["detail"]["message_fa"]


class TestDailyBrief:
    def test_brief_is_deterministic_per_day(self, client: TestClient) -> None:
        resp = client.get(
            "/v1/daily-brief/تهران",
            params={"day": "2026-12-04"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["brief"]["date_fa"] == "۱۳ آذر ۱۴۰۵"
        assert body["brief"]["weekday_fa"] == "جمعه"
        assert body["brief"]["air_quality"]["aqi_us"] == 42
        assert body["brief"]["poem"]["poem"]["id"] >= 1
        assert body["text_fa"] is None

    def test_include_text_renders_persian_card(self, client: TestClient) -> None:
        resp = client.get(
            "/v1/daily-brief/تهران",
            params={"day": "2026-12-04", "include_text": True},
        )
        text = resp.json()["text_fa"]
        assert "بریف صبحگاهی — تهران" in text
        assert "برآورد مدل" in text

    def test_sensitive_group_flows_through(self, client: TestClient) -> None:
        resp = client.get(
            "/v1/daily-brief/تهران",
            params={"day": "2026-12-04", "group": "elderly", "include_text": True},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["brief"]["advice"]["group"]["label_fa"] == "سالمندان"
        assert "توصیه (سالمندان)" in body["text_fa"]

    def test_invalid_day_is_persian_400(self, client: TestClient) -> None:
        resp = client.get("/v1/daily-brief/تهران", params={"day": "04/12/2026"})
        assert resp.status_code == 400
        body = resp.json()["detail"]
        assert body["code"] == "bad_request"
        assert "YYYY-MM-DD" in body["message_fa"]
