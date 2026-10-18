from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_calculate_targets():
    r = client.post("/targets/calculate", json={
        "weight_kg": 70, "height_cm": 175, "age": 20, "sex": "male",
        "activity": "moderate", "goal": "cut",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["calorie_target"] == 2133
    assert body["protein_g"] == 112


def test_minor_gets_422():
    r = client.post("/targets/calculate", json={
        "weight_kg": 55, "height_cm": 165, "age": 16, "sex": "female",
        "activity": "light", "goal": "cut",
    })
    assert r.status_code == 422
