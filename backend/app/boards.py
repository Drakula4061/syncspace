import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from .models import Board, BoardMember, User
from .security import current_user

router = APIRouter(prefix="/api/boards", tags=["boards"])

class Title(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=120)

class BoardOut(BaseModel):
    id: uuid.UUID
    title: str
    role: str
    updated_at: datetime

def out(board, role):
    return BoardOut(id=board.id, title=board.title, role=role, updated_at=board.updated_at)

def owned(board_id: uuid.UUID, user: User, db: Session) -> Board:
    m = db.get(BoardMember, (board_id, user.id))
    if not m:
        raise HTTPException(404, "Board not found")
    if m.role != "owner":
        raise HTTPException(403, "Only the owner can do that")
    return db.get(Board, board_id)

@router.get("", response_model=list[BoardOut])
def list_boards(q: str = "", user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = (select(Board, BoardMember.role).join(BoardMember, BoardMember.board_id == Board.id)
             .where(BoardMember.user_id == user.id).order_by(Board.updated_at.desc()))
    if q:
        query = query.where(Board.title.icontains(q, autoescape=True))
    return [out(b, role) for b, role in db.execute(query)]

@router.post("", status_code=201, response_model=BoardOut)
def create(body: Title, user: User = Depends(current_user), db: Session = Depends(get_db)):
    board = Board(owner_id=user.id, title=body.title)
    db.add(board)
    db.flush()
    db.add(BoardMember(board_id=board.id, user_id=user.id, role="owner"))
    db.commit()
    return out(board, "owner")

@router.patch("/{board_id}", response_model=BoardOut)
def rename(board_id: uuid.UUID, body: Title, user: User = Depends(current_user), db: Session = Depends(get_db)):
    board = owned(board_id, user, db)
    board.title = body.title
    db.commit()
    return out(board, "owner")

@router.delete("/{board_id}", status_code=204)
def delete(board_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(owned(board_id, user, db))
    db.commit()
