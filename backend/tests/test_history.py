import uuid
from fastapi.testclient import TestClient
from app.main import app
from app.security import cache
from .test_boards import signup

def test_restore_brings_back_deleted_item():
    for key in cache.scan_iter("rl:testclient:*"):
        cache.delete(key)
    with TestClient(app) as c:
        a = signup(c)
        base = f"/api/boards/{c.post('/api/boards', json={'title': 'H'}, headers=a).json()['id']}"
        url = f"{base}/elements/{uuid.uuid4()}"
        data = {"x": 0, "y": 0, "color": "#000000", "size": 3}
        c.put(url, json={"kind": "rect", "z_index": 1, "version": 0, "data": data}, headers=a)
        c.post(f"{base}/versions", headers=a)
        newest = c.get(f"{base}/history", headers=a).json()["versions"][0]["id"]
        c.delete(f"{url}?version=1", headers=a)
        assert c.post(f"{base}/versions/{newest}/restore", headers=a).status_code == 200
        assert len(c.get(f"{base}/elements", headers=a).json()["elements"]) == 1
        assert c.get(f"{base}/history", headers=a).json()["activity"]
