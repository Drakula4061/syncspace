# SyncSpace
Real-time collaborative whiteboard. **Status: steps 1-2 (backend, database, auth).** No frontend yet. Code has not been run yet.

## Architecture
React + Konva + Zustand  --REST/WebSocket-->  FastAPI  -->  PostgreSQL (durable state)
                                                      -->  Redis (rate limits; later presence, pub/sub)

    backend/app/   config.py    env settings
                   db.py        engine and sessions
                   models.py    all tables
                   security.py  hashing, JWT, rate limit
                   auth.py      auth and profile API
                   main.py      app, CORS, logging
    backend/tests/ auth tests
    frontend/      (step 3) src/{api,stores,pages,canvas}

## Run
    cp .env.example .env      # set JWT_SECRET: openssl rand -hex 32
    docker compose up --build # API docs: http://localhost:8000/docs
    docker compose run --rm api python -m pytest

## API (/api/auth)
| Method | Path | Purpose |
|---|---|---|
| POST | /register, /login | returns access token |
| POST | /logout | revokes all of the user's tokens |
| GET, PATCH | /me | read or rename profile |
| POST | /forgot-password, /reset-password | single-use, 30 min link |

No email provider yet: in development (DEV=true) the reset link is written to the API log.

## Roadmap
3 dashboard + boards API, 4 canvas, 5 realtime and permissions (element `version` rejects stale edits),
6 AI, 7 tasks/voting, 8 tests, 9 deployment. Add Alembic before the schema changes
(tables are currently created at startup). Profile pictures arrive with cloud storage.
