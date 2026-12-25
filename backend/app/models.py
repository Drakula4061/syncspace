import uuid
from datetime import datetime
from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import DateTime
from .db import Base

def pk():
    return mapped_column(primary_key=True, default=uuid.uuid4)

def fk(target, ondelete="CASCADE", **kw):
    return mapped_column(ForeignKey(target, ondelete=ondelete), **kw)

def now():
    return mapped_column(DateTime(timezone=True), server_default=func.now())

class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = pk()
    email: Mapped[str] = mapped_column(String(320), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str]
    avatar_url: Mapped[str | None]
    token_version: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = now()

class Board(Base):
    __tablename__ = "boards"
    id: Mapped[uuid.UUID] = pk()
    owner_id: Mapped[uuid.UUID] = fk("users.id", index=True)
    title: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = now()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class BoardMember(Base):
    __tablename__ = "board_members"
    board_id: Mapped[uuid.UUID] = fk("boards.id", primary_key=True)
    user_id: Mapped[uuid.UUID] = fk("users.id", primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(10))
    last_opened_at: Mapped[datetime] = now()
    __table_args__ = (CheckConstraint("role in ('owner','editor','viewer')"),)

class BoardElement(Base):
    __tablename__ = "board_elements"
    id: Mapped[uuid.UUID] = pk()
    board_id: Mapped[uuid.UUID] = fk("boards.id", index=True)
    kind: Mapped[str] = mapped_column(String(20))
    data: Mapped[dict] = mapped_column(JSONB)
    z_index: Mapped[int] = mapped_column(default=0)
    version: Mapped[int] = mapped_column(default=1)
    deleted: Mapped[bool] = mapped_column(default=False)

class BoardVersion(Base):
    __tablename__ = "board_versions"
    id: Mapped[uuid.UUID] = pk()
    board_id: Mapped[uuid.UUID] = fk("boards.id")
    created_by: Mapped[uuid.UUID | None] = fk("users.id", "SET NULL")
    snapshot: Mapped[list] = mapped_column(JSONB)
    created_at: Mapped[datetime] = now()
    __table_args__ = (Index("ix_versions_board_time", "board_id", "created_at"),)

class Activity(Base):
    __tablename__ = "activities"
    id: Mapped[uuid.UUID] = pk()
    board_id: Mapped[uuid.UUID] = fk("boards.id")
    user_id: Mapped[uuid.UUID | None] = fk("users.id", "SET NULL")
    action: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = now()
    __table_args__ = (Index("ix_activity_board_time", "board_id", "created_at"),)

class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[uuid.UUID] = pk()
    element_id: Mapped[uuid.UUID] = fk("board_elements.id", index=True)
    user_id: Mapped[uuid.UUID] = fk("users.id")
    body: Mapped[str] = mapped_column(String(2000))
    created_at: Mapped[datetime] = now()

class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[uuid.UUID] = pk()
    board_id: Mapped[uuid.UUID] = fk("boards.id", index=True)
    element_id: Mapped[uuid.UUID | None] = fk("board_elements.id", "SET NULL")
    assignee_id: Mapped[uuid.UUID | None] = fk("users.id", "SET NULL", index=True)
    title: Mapped[str] = mapped_column(String(200))
    priority: Mapped[str] = mapped_column(String(10), default="medium")
    status: Mapped[str] = mapped_column(String(12), default="todo")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("priority in ('low','medium','high')"),
                      CheckConstraint("status in ('todo','doing','done')"))

class Vote(Base):
    __tablename__ = "votes"
    id: Mapped[uuid.UUID] = pk()
    element_id: Mapped[uuid.UUID] = fk("board_elements.id")
    user_id: Mapped[uuid.UUID] = fk("users.id")
    __table_args__ = (UniqueConstraint("element_id", "user_id"),)

class Invitation(Base):
    __tablename__ = "invitations"
    id: Mapped[uuid.UUID] = pk()
    board_id: Mapped[uuid.UUID] = fk("boards.id", index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    role: Mapped[str] = mapped_column(String(10))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("role in ('editor','viewer')"),)
