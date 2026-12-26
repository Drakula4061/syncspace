import uuid
from fastapi.testclient import TestClient
from app.config import settings
from app.main import app
from app.security import cache
from .test_boards import signup

def test_invited_viewer_receives_changes_but_cannot_edit():
    for key in cache.scan_iter("rl:testclient:*"):
        cache.delete(key)
    with TestClient(app) as c:
        owner, guest = signup(c), signup(c)
        board = c.post("/api/boards", json={"title": "Live"}, headers=owner).json()["id"]
        token = c.post(f"/api/boards/{board}/invites", json={"role": "viewer"}, headers=owner).json()["token"]
        assert c.post("/api/invites/accept", json={"token": token}, headers=guest).status_code == 200
        url = f"/api/boards/{board}/elements/{uuid.uuid4()}"
        body = {"kind": "rect", "z_index": 1, "version": 0, "data": {"x": 1, "y": 2, "color": "#000000", "size": 3}}
        with c.websocket_connect(f"/api/boards/{board}/ws", headers={"origin": settings.frontend_url}) as ws:
            ws.send_json({"token": guest["Authorization"].split()[1]})
            assert ws.receive_json()["type"] == "joined"
            assert c.put(url, json=body, headers=guest).status_code == 403
            assert c.put(url, json=body, headers=owner).status_code == 200
            assert ws.receive_json()["type"] == "element"
