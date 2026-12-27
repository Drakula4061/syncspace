import os
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str
    redis_url: str
    jwt_secret: str = Field(min_length=32)
    access_minutes: int = 60
    frontend_url: str = os.getenv("RENDER_EXTERNAL_URL") or "http://localhost:5173"
    dev: bool = False

    @field_validator("database_url")
    @classmethod
    def use_psycopg(cls, url: str) -> str:
        # Hosts give postgres:// or postgresql://; SQLAlchemy needs the driver named
        return "postgresql+psycopg://" + url.split("://", 1)[1]

    @field_validator("frontend_url")
    @classmethod
    def no_slash(cls, url: str) -> str:
        return url.rstrip("/")

settings = Settings()
