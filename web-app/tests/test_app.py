"""The map app's own tests that need no database: health, the rules every change follows, and report bodies checked
before any query runs. The routes' database behaviour is proven by agentcloud.toml's checks (agc check)."""

import os

os.environ.setdefault("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)
SID = "browser-abcdefgh"


def test_health_answers_without_the_database() -> None:
    assert client.get("/api/health").json() == {"status": "ok"}


def test_changes_need_a_json_body() -> None:
    assert client.post("/api/issues", content="x=1", headers={"content-type": "text/plain"}).status_code == 415


def test_a_change_from_another_site_is_refused() -> None:
    r = client.post("/api/presence", json={"sid": SID}, headers={"origin": "https://elsewhere.example"})
    assert r.status_code == 403


def test_a_spot_off_the_map_answers_400_before_any_query() -> None:
    r = client.post("/api/issues", json={"x": -1, "y": 5, "kind": "Seam", "sid": SID})
    assert r.status_code == 400 and r.json()["error"]["code"] == "bad_request"


def test_an_unknown_kind_is_refused() -> None:
    assert client.post("/api/issues", json={"x": 1, "y": 1, "kind": "Spam", "sid": SID}).status_code == 400


def test_a_browser_id_that_does_not_fit_is_refused() -> None:
    assert client.post("/api/presence", json={"sid": "short"}).status_code == 400


def test_taking_back_a_malformed_id_is_404_without_a_query() -> None:
    assert client.request("DELETE", "/api/issues/not-a-uuid", json={"sid": SID}).status_code == 404


def test_admin_looking_paths_answer_404_not_the_map_page() -> None:
    for path in ("/admin", "/internal", "/debug", "/_debug", "/manage", "/dashboard", "/admin/users"):
        r = client.get(path)
        assert r.status_code == 404 and r.json()["error"]["code"] == "http", path


def test_unknown_api_paths_answer_json_404() -> None:
    r = client.get("/api/nothing-here")
    assert r.status_code == 404 and r.json()["error"]


def test_every_answer_asks_the_browser_to_stay_on_https() -> None:
    assert client.get("/api/health").headers["strict-transport-security"] == "max-age=15552000"
