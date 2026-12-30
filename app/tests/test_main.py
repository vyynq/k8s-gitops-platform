from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_list_items():
    r = client.get("/api/items")
    assert r.status_code == 200
    assert len(r.json()) == 3


def test_get_item_and_404():
    assert client.get("/api/items/1").json()["name"] == "keyboard"
    assert client.get("/api/items/42").status_code == 404


def test_probes():
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200


def test_metrics_use_route_template():
    client.get("/api/items/2")
    body = client.get("/metrics").text
    assert 'route="/api/items/{item_id}"' in body
    assert "http_request_duration_seconds_bucket" in body


def test_injected_errors(monkeypatch):
    monkeypatch.setenv("FAULT_ERROR_RATE", "1")
    assert client.get("/api/items").status_code == 500
    monkeypatch.setenv("FAULT_ERROR_RATE", "0")
    assert client.get("/api/items").status_code == 200
