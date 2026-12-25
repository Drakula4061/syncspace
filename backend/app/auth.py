import logging
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db
from .models import User
from .security import (DUMMY_HASH, current_user, hasher, make_token, rate_limit,
                       read_token, verify)

router = APIRouter(prefix="/api/auth", tags=["auth"])
log = logging.getLogger("syncspace.auth")
Password = Field(min_length=10, max_length=128)
Name = Field(min_length=1, max_length=80)

class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)

class Register(Credentials):
    name: str = Name
    password: str = Password

class Profile(BaseModel):
    name: str = Name

class Forgot(BaseModel):
    email: EmailStr

class Reset(BaseModel):
    token: str
    password: str = Password

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    name: str
    avatar_url: str | None

def by_email(db, email):
    return db.scalar(select(User).where(User.email == email.lower()))

@router.post("/register", status_code=201, dependencies=[Depends(rate_limit)])
def register(body: Register, db: Session = Depends(get_db)):
    user = User(email=body.email.lower(), name=body.name, password_hash=hasher.hash(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Email already registered")
    return {"access_token": make_token(user), "token_type": "bearer"}

@router.post("/login", dependencies=[Depends(rate_limit)])
def login(body: Credentials, db: Session = Depends(get_db)):
    user = by_email(db, body.email)
    ok = verify(user.password_hash if user else DUMMY_HASH, body.password)
    if not (user and ok):
        raise HTTPException(401, "Wrong email or password")
    return {"access_token": make_token(user), "token_type": "bearer"}

@router.post("/logout", status_code=204)
def logout(user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.token_version += 1
    db.commit()

@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user

@router.patch("/me", response_model=UserOut)
def edit_me(body: Profile, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.name = body.name
    db.commit()
    return user

@router.post("/forgot-password", status_code=202, dependencies=[Depends(rate_limit)])
def forgot(body: Forgot, db: Session = Depends(get_db)):
    user = by_email(db, body.email)
    if user and settings.dev:
        log.warning("Reset link: %s/reset#%s", settings.frontend_url, make_token(user, "reset", 30))
    return {"message": "If that account exists, a reset link was issued."}

@router.post("/reset-password", status_code=204, dependencies=[Depends(rate_limit)])
def reset(body: Reset, db: Session = Depends(get_db)):
    user = read_token(body.token, "reset", db)
    done = db.execute(update(User)
        .where(User.id == user.id, User.token_version == user.token_version)
        .values(password_hash=hasher.hash(body.password), token_version=User.token_version + 1))
    db.commit()
    if not done.rowcount:
        raise HTTPException(401, "Invalid or expired token")
