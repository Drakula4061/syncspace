import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from .elements import member, touch
from .models import Activity, BoardElement, BoardVersion, User
from .security import cache, current_user
from .versions import record, snapshot

router = APIRouter(prefix="/api/boards/{board_id}", tags=["history"])

def find(db, board_id, version_id) -> BoardVersion:
    found = db.get(BoardVersion, version_id)
    if not found or found.board_id != board_id:
        raise HTTPException(404, "Version not found")
    return found

@router.get("/history")
def history(board_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db)
    def latest(model, *columns):
        return db.execute(select(*columns, User.name).outerjoin(User)
                          .where(model.board_id == board_id).order_by(model.created_at.desc()).limit(30))
    return {"versions": [{"id": i, "at": at, "by": by} for i, at, by in
                         latest(BoardVersion, BoardVersion.id, BoardVersion.created_at)],
            "activity": [{"id": i, "action": a, "at": at, "by": by} for i, a, at, by in
                         latest(Activity, Activity.id, Activity.action, Activity.created_at)]}

@router.post("/versions", status_code=201)
def save(board_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db, write=True)
    snapshot(db, board_id, user)
    record(db, board_id, user, "saved a version")
    db.commit()
    return {"ok": True}

@router.get("/versions/{version_id}")
def view(board_id: uuid.UUID, version_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db)
    return find(db, board_id, version_id).snapshot

@router.post("/versions/{version_id}/restore")
def restore(board_id: uuid.UUID, version_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member(board_id, user, db, write=True)
    target = {e["id"]: e for e in find(db, board_id, version_id).snapshot}
    snapshot(db, board_id, user)  # so a restore can itself be undone
    for el in db.scalars(select(BoardElement).where(BoardElement.board_id == board_id).with_for_update()):
        old = target.get(str(el.id))
        if old:
            el.kind, el.data, el.z_index, el.deleted = old["kind"], old["data"], old["z_index"], False
        elif not el.deleted:
            el.deleted = True
        else:
            continue
        el.version += 1
    record(db, board_id, user, "restored an earlier version")
    touch(db, board_id)
    cache.publish(f"board:{board_id}", json.dumps({"type": "restore"}))
    return {"ok": True}
