import json
import uuid
from datetime import date, datetime, time, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from .elements import member
from .models import BoardElement, BoardMember, Task, User, Vote
from .security import cache, current_user

router = APIRouter(prefix="/api/boards/{board_id}", tags=["tasks"])

class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    assignee_id: uuid.UUID | None = None
    priority: Literal["low", "medium", "high"] = "medium"
    status: Literal["todo", "doing", "done"] = "todo"
    due: date | None = None

def done(db, board_id):
    db.commit()
    cache.publish(f"board:{board_id}", json.dumps({"type": "work"}))
    return {"ok": True}

def element(db, board_id, element_id):
    found = db.get(BoardElement, element_id)
    if not found or found.board_id != board_id or found.deleted:
        raise HTTPException(404, "Item not found")

def fill(task, body, board_id, db):
    if body.assignee_id and not db.get(BoardMember, (board_id, body.assignee_id)):
        raise HTTPException(422, "Assignee must be a board member")
    for name in ("title", "assignee_id", "priority", "status"):
        setattr(task, name, getattr(body, name))
    task.due_at = datetime.combine(body.due, time(), timezone.utc) if body.due else None

def find(db, board_id, task_id) -> Task:
    task = db.get(Task, task_id)
    if not task or task.board_id != board_id:
        raise HTTPException(404, "Task not found")
    return task

@router.get("/work")
def work(board_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db)
    people = db.execute(select(User.id, User.name).join(BoardMember, BoardMember.user_id == User.id)
                        .where(BoardMember.board_id == board_id))
    tasks = db.scalars(select(Task).where(Task.board_id == board_id).order_by(Task.due_at, Task.title))
    rows = db.execute(select(Vote.element_id, Vote.user_id, BoardElement.data).join(BoardElement)
                      .where(BoardElement.board_id == board_id, BoardElement.deleted.is_(False)))
    votes = {}
    for element_id, voter, data in rows:
        v = votes.setdefault(element_id, {"id": element_id, "text": data.get("text", ""), "count": 0, "mine": False})
        v["count"] += 1
        v["mine"] = v["mine"] or voter == user.id
    return {"members": [{"id": i, "name": n} for i, n in people],
            "votes": sorted(votes.values(), key=lambda v: -v["count"]),
            "tasks": [{"id": t.id, "title": t.title, "assignee_id": t.assignee_id, "priority": t.priority,
                       "status": t.status, "due": t.due_at.date() if t.due_at else None} for t in tasks]}

@router.post("/tasks", status_code=201)
def add(board_id: uuid.UUID, body: TaskIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db, write=True)
    task = Task(board_id=board_id)
    fill(task, body, board_id, db)
    db.add(task)
    return done(db, board_id)

@router.put("/tasks/{task_id}")
def edit(board_id: uuid.UUID, task_id: uuid.UUID, body: TaskIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db, write=True)
    fill(find(db, board_id, task_id), body, board_id, db)
    return done(db, board_id)

@router.delete("/tasks/{task_id}")
def remove(board_id: uuid.UUID, task_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db, write=True)
    db.delete(find(db, board_id, task_id))
    return done(db, board_id)

@router.post("/votes/{element_id}")
def vote(board_id: uuid.UUID, element_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db)
    element(db, board_id, element_id)
    old = db.scalar(select(Vote).where(Vote.element_id == element_id, Vote.user_id == user.id))
    db.delete(old) if old else db.add(Vote(element_id=element_id, user_id=user.id))
    return done(db, board_id)
