import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from . import auth, boards, ai, elements, models, realtime, tasks, history  # noqa: F401 (registers tables)
from .config import settings
from .db import Base, engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

@asynccontextmanager
async def lifespan(_):
    Base.metadata.create_all(engine)
    yield

app = FastAPI(title="SyncSpace API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_url],
                   allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])
app.include_router(auth.router)
app.include_router(boards.router)
app.include_router(elements.router)
app.include_router(realtime.router)
app.include_router(ai.router)
app.include_router(tasks.router)
app.include_router(history.router)

@app.get("/health")
def health():
    return {"status": "ok"}

# Production image only: serve the built frontend. Must stay after all routes.
if os.path.isdir("static"):
    app.mount("/", StaticFiles(directory="static", html=True))
