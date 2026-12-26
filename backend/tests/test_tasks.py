import uuid
from fastapi.testclient import TestClient
from app.main import app
from app.security import cache
from .test_boards import signup

def test_votes_toggle_and_tasks_are_private():
    for key in cache.scan_iter("rl:testclient:*"):
        cache.delete(key)
    with TestClient(app) as c:
        a, b = signup(c), signup(c)
        base = f"/api/boards/{c.post('/api/boards', json={'title': 'W'}, headers=a).json()['id']}"
        note = str(uuid.uuid4())
        data = {"x": 0, "y": 0, "color": "#000000", "size": 3, "text": "Idea"}
        c.put(f"{base}/elements/{note}", json={"kind": "sticky", "z_index": 1, "version": 0, "data": data}, headers=a)
        assert c.post(f"{base}/votes/{note}", headers=a).status_code == 200
        assert c.get(f"{base}/work", headers=a).json()["votes"][0]["count"] == 1
        c.post(f"{base}/votes/{note}", headers=a)
        assert c.get(f"{base}/work", headers=a).json()["votes"] == []
        assert c.post(f"{base}/tasks", json={"title": "Do it", "due": "2027-01-05"}, headers=a).status_code == 201
        assert c.get(f"{base}/work", headers=a).json()["tasks"][0]["due"] == "2027-01-05"
        assert c.get(f"{base}/work", headers=b).status_code == 404
