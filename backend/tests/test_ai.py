from fastapi.testclient import TestClient
from app import ai
from app.main import app
from app.security import cache
from .test_boards import signup

def test_ai_answer_is_validated(monkeypatch):
    for key in cache.scan_iter("rl:testclient:*"):
        cache.delete(key)
    answer = {"categories": [{"name": "A", "ideas": ["one"]}]}
    monkeypatch.setattr(ai, "ask", lambda *_: answer)
    with TestClient(app) as c:
        head = signup(c)
        url = f"/api/boards/{c.post('/api/boards', json={'title': 'AI'}, headers=head).json()['id']}/ai"
        body = {"mode": "ideas", "prompt": "coffee"}
        assert c.post(url, json=body, headers=head).json() == answer
        answer = {"wrong": 1}
        assert c.post(url, json=body, headers=head).status_code == 502
