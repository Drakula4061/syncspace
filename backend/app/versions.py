from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from .models import Activity, BoardElement, BoardVersion

def snapshot(db, board_id, user):
    rows = db.scalars(select(BoardElement).where(BoardElement.board_id == board_id, BoardElement.deleted.is_(False)))
    db.add(BoardVersion(board_id=board_id, created_by=user.id, snapshot=[
        {"id": str(e.id), "kind": e.kind, "data": e.data, "z_index": e.z_index} for e in rows]))

def snapshot_if_due(db, board_id, user):
    latest = db.scalar(select(func.max(BoardVersion.created_at)).where(BoardVersion.board_id == board_id))
    if not latest or datetime.now(timezone.utc) - latest > timedelta(minutes=10):
        snapshot(db, board_id, user)

def record(db, board_id, user, action):
    db.add(Activity(board_id=board_id, user_id=user.id, action=action))
