import uuid
from fastapi.testclient import TestClient
from app.main import app
from app.security import cache
from .test_boards import signup

def test_elements_persist_and_reject_stale_edits():
    for key in cache.scan_iter("rl:testclient:*"):
        cache.delete(key)
    with TestClient(app) as c:
        a, b = signup(c), signup(c)
        board = c.post("/api/boards", json={"title": "T"}, headers=a).json()["id"]
        base = f"/api/boards/{board}/elements"
        url = f"{base}/{uuid.uuid4()}"
        body = {"kind": "rect", "z_index": 1, "version": 0, "data": {"x": 1, "y": 2, "color": "#000000", "size": 3}}
        assert c.put(url, json=body, headers=b).status_code == 404
        assert c.put(url, json=body, headers=a).json() == {"version": 1}
        assert c.put(url, json={**body, "version": 7}, headers=a).status_code == 409
        assert len(c.get(base, headers=a).json()["elements"]) == 1
        assert c.delete(url + "?version=1", headers=a).status_code == 200
        assert c.get(base, headers=a).json()["elements"] == []
