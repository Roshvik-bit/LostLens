# LostLens — Local Development Guide

## Prerequisites

- **Python:** `3.12.x` managed via `uv` (`uv python install 3.12`)
- **Node.js:** `22 LTS` recommended (`brew install node@22` or `nvm install 22`)
- **Database:** PostgreSQL 15+ with `pgvector` extension enabled (e.g., Supabase Postgres or Homebrew `postgresql@16` + `pgvector`)

## Environment Setup

1. Copy `.env.example` to `.env` at the repository root and fill in `DATABASE_URL`, `JWT_SECRET_KEY`, and (for later stages) `GEMINI_API_KEY` and `SUPABASE_*` values:
   ```bash
   cp .env.example .env
   ```

## Backend Setup & Run

```bash
cd backend
uv sync
uv run alembic upgrade head   # Once DATABASE_URL points to a running Postgres + pgvector DB
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Run backend tests:
```bash
cd backend
uv run pytest -v
```

## Frontend Setup & Run

```bash
cd frontend
npm install
npm run dev
```

Run frontend tests and build:
```bash
cd frontend
npm test
npm run build
```
