import asyncio
import hashlib
import json
import math
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, WebSocket
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from .config import settings
from .db import engine, get_db
from .elements import member
from .models import BoardMember, Invitation, User
from .security import current_user, rate_limit, read_token

router = APIRouter()

class Role(BaseModel):
    role: Literal["editor", "viewer"]

class Accept(BaseModel):
    token: str = Field(max_length=100)

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

@router.post("/api/boards/{board_id}/invites", status_code=201)
def invite(board_id: uuid.UUID, body: Role, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if member(board_id, user, db).role != "owner":
        raise HTTPException(403, "Only the owner can invite")
    token = secrets.token_urlsafe(32)
    db.add(Invitation(board_id=board_id, role=body.role, token_hash=digest(token),
                      expires_at=datetime.now(timezone.utc) + timedelta(days=7)))
    db.commit()
    return {"token": token}

@router.post("/api/invites/accept", dependencies=[Depends(rate_limit)])
def accept(body: Accept, user: User = Depends(current_user), db: Session = Depends(get_db)):
    found = db.scalar(select(Invitation).where(Invitation.token_hash == digest(body.token)))
    if not found or found.expires_at < datetime.now(timezone.utc):
        raise HTTPException(404, "This invite link is invalid or has expired")
    board_id = found.board_id
    db.execute(insert(BoardMember).values(board_id=board_id, user_id=user.id, role=found.role)
               .on_conflict_do_nothing())
    db.commit()
    return {"board_id": board_id}

def check(token, board_id) -> str:
    with Session(engine) as db:
        user = read_token(token, "access", db)
        member(board_id, user, db)
        return user.name

@router.websocket("/api/boards/{board_id}/ws")
async def live(ws: WebSocket, board_id: uuid.UUID):
    if ws.headers.get("origin") != settings.frontend_url:
        return await ws.close(4403)
    await ws.accept()
    try:
        token = (await asyncio.wait_for(ws.receive_json(), 5))["token"]
        name = await run_in_threadpool(check, token, board_id)
    except Exception:
        return await ws.close(4401)
    channel, peer, last = f"board:{board_id}", uuid.uuid4().hex, 0.0
    client = aioredis.from_url(settings.redis_url)
    pubsub = client.pubsub()
    await pubsub.subscribe(channel)

    async def forward():
        async for m in pubsub.listen():
            if m["type"] == "message":
                await ws.send_text(m["data"].decode())

    async def send(kind, **extra):
        await client.publish(channel, json.dumps({"type": kind, "peer": peer, "name": name, **extra}))

    await ws.send_json({"type": "joined", "peer": peer})
    task = asyncio.create_task(forward())
    try:
        while True:
            raw = await ws.receive_text()
            if len(raw) > 200:
                break
            m = json.loads(raw)
            if m["type"] == "ping":
                await run_in_threadpool(check, token, board_id)
                await send("presence")
            elif m["type"] == "cursor" and time.monotonic() - last > 0.03:
                x, y = float(m["x"]), float(m["y"])
                if math.isfinite(x) and math.isfinite(y):
                    last = time.monotonic()
                    await send("cursor", x=x, y=y)
    except Exception:
        pass  # disconnect, bad message or access revoked
    finally:
        task.cancel()
        await send("leave")
        await pubsub.aclose()
        await client.aclose()
        try:
            await ws.close()
        except RuntimeError:
            pass
