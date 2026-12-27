# SyncSpace

A real-time collaborative whiteboard with AI-assisted brainstorming, built with React, FastAPI, PostgreSQL and Redis.

![Two users working on an AI-generated mind map](docs/collaboration.png)

## Features
- **Whiteboard:** pen, shapes, arrows, text and sticky notes; move, resize, rotate, undo/redo, zoom and PNG export.
- **Live collaboration:** shared cursors, online indicators, invite links with editor or viewer access, autosave and stale-edit detection.
- **AI assistant (Google Gemini):** brainstorming, flowcharts, mind maps and board summaries, plus voice notes through the browser.
- **Planning:** voting on ideas, and tasks with assignee, priority, status and deadline.
- **Version history:** activity log, version previews and restore.
- **Accounts:** registration, login, password reset and profile name.

## Tech stack
| Layer | Tools |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS, Konva, Zustand |
| Backend | FastAPI, SQLAlchemy, WebSockets |
| Data | PostgreSQL, Redis (pub/sub and rate limiting) |
| Running | Docker Compose |

## How it works
    Browser --REST--> FastAPI --> PostgreSQL (saved state)
    Browser <--WebSocket-- FastAPI <--> Redis pub/sub (live updates, cursors)

Every change is saved through the REST API and then broadcast to the other users on the board. Each item has a version number, so an edit made from stale data is rejected.

## Security
Argon2 password hashing, revocable JWTs, permission checks on the server, input validation, rate limits on sensitive endpoints, and secrets kept in `.env`.

## Run locally
Requires Docker Desktop.

1. Copy `.env.example` to `.env`.
2. Set `JWT_SECRET` to a random string of at least 32 characters.
3. For the AI features, add `GEMINI_API_KEY` (and optionally `GEMINI_MODEL`).
4. Run `docker compose up --build`, then open http://localhost:5173.

Tests: `docker compose exec api python -m pytest`

API documentation: http://localhost:8000/docs

## Status and roadmap
Runs locally; not deployed yet. Planned:

- Production setup and deployment, database migrations and email delivery
- Frontend tests
- Image uploads, connectors, grid and alignment, PDF export
- Presentation and focus modes, comments, templates, profile pictures
- Member management, and automatic grouping and duplicate detection for notes
