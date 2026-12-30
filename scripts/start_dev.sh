#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "Starting PostgreSQL 16 and MongoDB 7 via Docker Compose..."
docker compose up -d postgres mongodb

echo "Waiting for databases..."
sleep 4

if [ ! -d backend/.venv ]; then
  python3 -m venv backend/.venv
  backend/.venv/bin/pip install -r backend/requirements.txt
fi

echo "Running Alembic migrations and seeding Shramii scenario..."
(cd backend && .venv/bin/alembic upgrade head && PYTHONPATH=. .venv/bin/python -c "from app.db.postgres import get_session_factory; from app.db.seed import seed_database; db=get_session_factory()(); print(seed_database(db)); db.close()")

echo "Launching FastAPI backend (:8000) and Vite frontend (:5173)..."
(cd backend && PYTHONPATH=. .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000) &
BACK_PID=$!

(cd frontend && npm run dev -- --host 0.0.0.0 --port 5173) &
FRONT_PID=$!

trap "kill $BACK_PID $FRONT_PID 2>/dev/null || true" EXIT
wait
