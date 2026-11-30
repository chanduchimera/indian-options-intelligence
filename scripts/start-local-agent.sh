#!/usr/bin/env bash
# Linux/agent fallback without Docker: SQLite backend + Next.js frontend
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="${HOME}/.local/share/fnm:${PATH}"
eval "$(fnm env --shell bash 2>/dev/null)" || true
fnm use 24 >/dev/null 2>&1 || true

cd "$ROOT"
cp -n .env.example .env 2>/dev/null || true

# Force SQLite for agent
export DATABASE_URL="${DATABASE_URL:-sqlite+aiosqlite:///./dev.db}"
export REDIS_ENABLED=false
export JWT_SECRET_KEY="${JWT_SECRET_KEY:-DEV_ONLY_CHANGE_ME_IN_ENV_32CHARS_MIN_ABCDEF}"
export CORS_ORIGINS="http://localhost:3847,http://127.0.0.1:3847"
export COOKIE_SECURE=false
export SEED_ADMIN_ON_STARTUP=true

cd "$ROOT/backend"
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt

uvicorn app.main:app --host 127.0.0.1 --port 8847 &
BACK_PID=$!
echo $BACK_PID > /tmp/ioi-backend.pid

cd "$ROOT/frontend"
export NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8847
npm run dev -- --port 3847 --hostname 127.0.0.1 &
FRONT_PID=$!
echo $FRONT_PID > /tmp/ioi-frontend.pid

echo "Backend PID $BACK_PID  http://127.0.0.1:8847"
echo "Frontend PID $FRONT_PID http://127.0.0.1:3847"
