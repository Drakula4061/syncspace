import json
import uuid
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import get_db
from .models import Board, BoardElement, BoardMember, User
from .security import cache, current_user
from .versions import record, snapshot_if_due

router = APIRouter(prefix="/api/boards/{board_id}/elements", tags=["elements"])

class Data(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    x: float
    y: float
    rotation: float = 0
    width: float = 0
    height: float = 0
    points: list[float] = Field(default=[], max_length=10000)
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    size: float = Field(ge=1, le=60)
    text: str = Field(default="", max_length=2000)

class Element(BaseModel):
    kind: Literal["pen", "line", "arrow", "rect", "ellipse", "triangle", "sticky", "text"]
    data: Data
    z_index: int = Field(ge=0, le=1_000_000_000)
    version: int = Field(ge=0)

def member(board_id, user, db, write=False) -> BoardMember:
    m = db.get(BoardMember, (board_id, user.id))
    if not m:
        raise HTTPException(404, "Board not found")
    if write and m.role == "viewer":
        raise HTTPException(403, "You can only view this board")
    return m

def change(db, board_id, element_id, version, **values):
    done = db.execute(update(BoardElement).where(
        BoardElement.id == element_id, BoardElement.board_id == board_id,
        BoardElement.version == version).values(version=version + 1, **values))
    if not done.rowcount:
        raise HTTPException(409, "Someone else changed this item. The board was reloaded.")

def publish(board_id, element_id, version, element, client):
    cache.publish(f"board:{board_id}", json.dumps({"type": "element", "id": str(element_id),
        "version": version, "element": element, "by": client}))

def touch(db, board_id):
    db.execute(update(Board).where(Board.id == board_id).values(updated_at=func.now()))
    db.commit()

@router.get("")
def read(board_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    role = member(board_id, user, db).role
    rows = db.scalars(select(BoardElement).where(BoardElement.board_id == board_id,
                      BoardElement.deleted.is_(False)).order_by(BoardElement.z_index))
    return {"title": db.get(Board, board_id).title, "role": role, "elements": [
        {"id": e.id, "kind": e.kind, "data": e.data, "z_index": e.z_index, "version": e.version}
        for e in rows]}

@router.put("/{element_id}")
def save(board_id: uuid.UUID, element_id: uuid.UUID, body: Element, client: str = "",
         user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db, write=True)
    snapshot_if_due(db, board_id, user)
    values = {"kind": body.kind, "data": body.data.model_dump(), "z_index": body.z_index}
    if body.version == 0:
        db.add(BoardElement(id=element_id, board_id=board_id, **values))
        try:
            db.flush()
        except IntegrityError:
            raise HTTPException(409, "That item already exists")
    else:
        change(db, board_id, element_id, body.version, deleted=False, **values)
    record(db, board_id, user, f"{'changed' if body.version else 'added'} item: {body.kind}")
    touch(db, board_id)
    publish(board_id, element_id, body.version + 1, {"id": str(element_id), **values}, client)
    return {"version": body.version + 1}

@router.delete("/{element_id}")
def remove(board_id: uuid.UUID, element_id: uuid.UUID, version: int, client: str = "",
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db, write=True)
    snapshot_if_due(db, board_id, user)
    change(db, board_id, element_id, version, deleted=True)
    record(db, board_id, user, "deleted an item")
    touch(db, board_id)
    publish(board_id, element_id, version + 1, None, client)
    return {"version": version + 1}
