import json
import logging
import os
import uuid
from typing import Literal
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from .elements import member
from .models import BoardElement, User
from .security import current_user, rate_limit

router = APIRouter()
log = logging.getLogger("syncspace.ai")

class Ask(BaseModel):
    mode: Literal["ideas", "diagram", "mindmap", "summary"]
    prompt: str = Field(default="", max_length=1000)

class Category(BaseModel):
    name: str = Field(max_length=60)
    ideas: list[str] = Field(max_length=8)

class Ideas(BaseModel):
    categories: list[Category] = Field(max_length=6)

class Node(BaseModel):
    id: str
    label: str = Field(max_length=100)

class Edge(BaseModel):
    source: str
    target: str

class Graph(BaseModel):
    nodes: list[Node] = Field(max_length=20)
    edges: list[Edge] = Field(max_length=30)

class Summary(BaseModel):
    summary: str
    decisions: list[str]
    actions: list[str]

GRAPH = '{"nodes":[{"id":"1","label":"short text"}],"edges":[{"source":"1","target":"2"}]}'
MODES = {
    "ideas": (Ideas, 'Brainstorm ideas, at most 4 categories of 4 short ideas. JSON: {"categories":[{"name":"","ideas":[""]}]}'),
    "diagram": (Graph, "Make a flowchart with at most 10 steps. JSON: " + GRAPH),
    "mindmap": (Graph, "Make a mind map as a tree with one central node, at most 12 nodes. JSON: " + GRAPH),
    "summary": (Summary, 'Summarize this meeting board. Do not invent facts. JSON: {"summary":"","decisions":[""],"actions":[""]}'),
}

def ask(instruction: str, text: str) -> dict:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise HTTPException(503, "Add GEMINI_API_KEY to .env and restart")
    model = os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"
    try:
        r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                       headers={"x-goog-api-key": key}, timeout=60, json={
                           "systemInstruction": {"parts": [{"text": instruction}]},
                           "contents": [{"role": "user", "parts": [{"text": text}]}],
                           "generationConfig": {"responseMimeType": "application/json"}})
        r.raise_for_status()
        parts = r.json()["candidates"][0]["content"]["parts"]
        return json.loads(__import__("re").sub(r",\s*([}\]])", r"\1", "".join(p.get("text", "") for p in parts if not p.get("thought"))))
    except httpx.HTTPStatusError as e:
        log.warning("Gemini %s: %s", e.response.status_code, e.response.text[:500])
        raise HTTPException(502, f"Google returned error {e.response.status_code}")
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        log.exception("Gemini request failed")
        raise HTTPException(502, "The AI did not return a usable answer. Try again.")

@router.post("/api/boards/{board_id}/ai", dependencies=[Depends(rate_limit)])
def generate(board_id: uuid.UUID, body: Ask, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db, write=True)
    text = body.prompt.strip()
    if body.mode == "summary":
        rows = db.scalars(select(BoardElement).where(BoardElement.board_id == board_id, BoardElement.deleted.is_(False)))
        text = "\n".join(e.data["text"] for e in rows if e.data.get("text"))[:12000]
    if not text:
        raise HTTPException(422, "Add some text first")
    schema, instruction = MODES[body.mode]
    try:
        return schema.model_validate(ask(instruction, text))
    except ValidationError:
        raise HTTPException(502, "The AI answer had the wrong shape. Try again.")

