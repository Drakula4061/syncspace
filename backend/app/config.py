from pydantic import Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str
    redis_url: str
    jwt_secret: str = Field(min_length=32)
    access_minutes: int = 60
    frontend_url: str = "http://localhost:5173"
    dev: bool = False

settings = Settings()
