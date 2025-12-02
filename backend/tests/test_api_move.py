from fastapi.testclient import TestClient
from backend.api.app import app

def test_ai_move_basic():
    client = TestClient(app)
    board = [[" "] * 3 for _ in range(3)]
    resp = client.post("/v1/move", json={"board": board, "mark": "X", "skill": "easy"})
    assert resp.status_code == 200
    data = resp.json()
    assert 0 <= data["row"] <= 2
    assert 0 <= data["col"] <= 2
