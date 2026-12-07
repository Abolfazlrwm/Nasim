from fastapi.testclient import TestClient
from nasim_api.config import Settings
from nasim_api.main import build_app


def test_directory_paging_and_day_fal_compatibility(client: TestClient) -> None:
    first = client.get("/v1/cities/directory", params={"limit": 5}).json()
    next_page = client.get("/v1/cities/directory", params={"limit": 5, "offset": 5}).json()
    assert first["total"] == 1481 and first["year"] == 1404
    assert not ({c["id"] for c in first["cities"]} & {c["id"] for c in next_page["cities"]})
    daily = client.get("/v1/poetry/fal", params={"day": "2026-12-07"})
    assert daily.status_code == 200 and daily.json()["interpretation_fa"]
    first_draw = client.post("/v1/poetry/draw", json={})
    assert first_draw.headers["cache-control"] == "no-store"
    record = first_draw.json()
    assert record["interpretation_fa"] and len(record["lines"]) == 2
    repeat = client.post("/v1/poetry/draw", json={"previous": record["card_id"]})
    assert repeat.status_code == 200 and repeat.json()["card_id"] != record["card_id"]


def test_chat_cors_preflight_requires_listed_origin() -> None:
    client = TestClient(build_app(Settings(cors_origins=["https://nasim.local"])))
    headers = {"origin": "https://nasim.local", "access-control-request-method": "POST"}
    assert client.options("/v1/chat", headers=headers).status_code == 200
    headers["origin"] = "https://other.example"
    assert client.options("/v1/chat", headers=headers).status_code == 400


def test_coordinate_filter_pages_and_detail_are_consistent(client: TestClient) -> None:
    base = "/v1/cities/directory"
    assert client.get(base, params={"limit": 1, "has_coordinates": True}).json()["total"] == 1008
    first = client.get(base, params={"limit": 1, "has_coordinates": False}).json()
    assert first["next_offset"] == 1 and first["total"] == 473
    city = first["cities"][0]
    assert city["lat"] is None
    assert client.get(f"{base}/{city['admin_id']}").json() == city
    last = client.get(base, params={"offset": 472, "has_coordinates": False}).json()
    assert last["next_offset"] is None and len(last["cities"]) == 1
    assert client.get(f"{base}/1").status_code == 404
    assert client.get(f"{base}/0").status_code == 422
