import uuid
from fastapi.testclient import TestClient
from app.main import app
from app.security import cache

def signup(c):
    r = c.post("/api/auth/register", json={"email": f"{uuid.uuid4().hex}@example.com",
               "password": "correct-horse-battery", "name": "Ada"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}

def test_boards_are_private_to_members():
    for key in cache.scan_iter("rl:testclient:*"):
        cache.delete(key)
    with TestClient(app) as c:
        a, b = signup(c), signup(c)
        board = c.post("/api/boards", json={"title": "Roadmap"}, headers=a).json()
        url = f"/api/boards/{board['id']}"
        assert len(c.get("/api/boards?q=road", headers=a).json()) == 1
        assert c.get("/api/boards", headers=b).json() == []
        assert c.delete(url, headers=b).status_code == 404
        assert c.patch(url, json={"title": "Plan"}, headers=a).json()["title"] == "Plan"
        assert c.delete(url, headers=a).status_code == 204
