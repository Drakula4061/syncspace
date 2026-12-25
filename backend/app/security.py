import uuid
from datetime import datetime, timedelta, timezone
import jwt
import redis
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db
from .models import User

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("timing-equaliser")
cache = redis.from_url(settings.redis_url)
bearer = HTTPBearer()

def verify(hashed: str, password: str) -> bool:
    try:
        return hasher.verify(hashed, password)
    except Argon2Error:
        return False

def make_token(user: User, kind="access", minutes=settings.access_minutes) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    claims = {"sub": str(user.id), "ver": user.token_version, "typ": kind, "exp": exp}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")

def read_token(token: str, kind: str, db: Session) -> User:
    try:
        c = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"],
                       options={"require": ["sub", "exp", "typ", "ver"]})
        user = db.get(User, uuid.UUID(c["sub"]))
        if c["typ"] != kind or not user or user.token_version != c["ver"]:
            raise ValueError
        return user
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, "Invalid or expired token")

def current_user(cred=Depends(bearer), db: Session = Depends(get_db)) -> User:
    return read_token(cred.credentials, "access", db)

def rate_limit(request: Request):
    key = f"rl:{request.client.host}:{request.url.path}"
    pipe = cache.pipeline()
    pipe.set(key, 0, ex=60, nx=True)
    pipe.incr(key)
    if pipe.execute()[1] > 10:
        raise HTTPException(429, "Too many requests. Try again in a minute.")
