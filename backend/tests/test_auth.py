import uuid
from fastapi.testclient import TestClient
from app.main import app
from app.security import cache

def test_register_login_logout():
    for key in cache.scan_iter("rl:testclient:*"):
        cache.delete(key)
    creds = {"email": f"{uuid.uuid4().hex}@example.com", "password": "correct-horse-battery"}
    with TestClient(app) as c:
        r = c.post("/api/auth/register", json={**creds, "name": "Ada"})
        assert r.status_code == 201
        assert c.post("/api/auth/register", json={**creds, "name": "Ada"}).status_code == 409
        assert c.post("/api/auth/login", json={**creds, "password": "nope"}).status_code == 401
        head = {"Authorization": f"Bearer {r.json()['access_token']}"}
        assert c.get("/api/auth/me", headers=head).json()["name"] == "Ada"
        assert c.post("/api/auth/logout", headers=head).status_code == 204
        assert c.get("/api/auth/me", headers=head).status_code == 401
