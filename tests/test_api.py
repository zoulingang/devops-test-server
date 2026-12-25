import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_crud_flow(client):
    r = client.post(
        "/api/customers",
        json={"name": "Alice", "email": "alice@example.com", "company": "Acme"},
    )
    assert r.status_code == 201
    customer = r.json()
    assert customer["name"] == "Alice"
    assert customer["id"] > 0
    assert customer["created_at"]

    r = client.get("/api/customers")
    assert [c["name"] for c in r.json()] == ["Alice"]

    r = client.put(
        f"/api/customers/{customer['id']}", json={"name": "Alice Li", "phone": "123"}
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Alice Li"
    assert r.json()["phone"] == "123"

    r = client.delete(f"/api/customers/{customer['id']}")
    assert r.status_code == 204
    assert client.get(f"/api/customers/{customer['id']}").status_code == 404


def test_name_required(client):
    assert client.post("/api/customers", json={"name": ""}).status_code == 422


def test_missing_customer_returns_404(client):
    assert client.get("/api/customers/999").status_code == 404
    assert client.put("/api/customers/999", json={"name": "x"}).status_code == 404
    assert client.delete("/api/customers/999").status_code == 404


def test_level_persisted_on_create_and_update(client):
    r = client.post("/api/customers", json={"name": "Bob", "level": "金卡"})
    assert r.status_code == 201
    customer = r.json()
    assert customer["level"] == "金卡"

    r = client.get(f"/api/customers/{customer['id']}")
    assert r.json()["level"] == "金卡"

    r = client.put(
        f"/api/customers/{customer['id']}", json={"name": "Bob", "level": "钻石"}
    )
    assert r.status_code == 200
    assert r.json()["level"] == "钻石"


def test_level_defaults_to_normal(client):
    r = client.post("/api/customers", json={"name": "Carol"})
    assert r.status_code == 201
    assert r.json()["level"] == "普通"


def test_list_filters_by_level(client):
    client.post("/api/customers", json={"name": "A", "level": "普通"})
    client.post("/api/customers", json={"name": "B", "level": "金卡"})
    client.post("/api/customers", json={"name": "C", "level": "金卡"})

    r = client.get("/api/customers", params={"level": "金卡"})
    assert r.status_code == 200
    assert sorted(c["name"] for c in r.json()) == ["B", "C"]

    r = client.get("/api/customers", params={"level": "钻石"})
    assert r.json() == []

    r = client.get("/api/customers")
    assert len(r.json()) == 3


def test_invalid_level_rejected(client):
    r = client.post("/api/customers", json={"name": "Dave", "level": "黑金"})
    assert r.status_code == 422
