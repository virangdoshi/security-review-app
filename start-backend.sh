#!/bin/bash
# Security Design Review Assistant — Backend-only launcher (local venv)

set -euo pipefail

cd "$(dirname "$0")"

echo "Starting Security Design Review Assistant — backend only"
echo ""

check_service() {
  local port=$1
  local service_name=$2
  if lsof -i :"$port" >/dev/null 2>&1; then
    echo "$service_name already running on port $port"
    return 0
  fi
  echo "$service_name not running on port $port"
  return 1
}

stop_service() {
  local port=$1
  local service_name=$2
  echo "Stopping $service_name on port $port..."
  local pids
  pids=$(lsof -t -i :"$port" 2>/dev/null || true)
  if [ -n "$pids" ]; then
    kill -TERM $pids 2>/dev/null || true
    sleep 2
    local remaining
    remaining=$(lsof -t -i :"$port" 2>/dev/null || true)
    if [ -n "$remaining" ]; then
      kill -KILL $remaining 2>/dev/null || true
    fi
    echo "$service_name stopped"
  else
    echo "No $service_name process on port $port"
  fi
}

_gen_secret() {
  python3 -c "import secrets; print(secrets.token_urlsafe(48))"
}

_gen_fernet() {
  python3 -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
}

start_backend() {
  if [ ! -f "backend/app/main.py" ]; then
    echo "backend/app/main.py not found — run from repo root."
    exit 1
  fi

  if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 is required."
    exit 1
  fi

  if command -v docker >/dev/null 2>&1 && [ -f docker-compose.yml ]; then
    echo "Ensuring Postgres (docker compose db) is up..."
    docker compose up -d db >/dev/null 2>&1 || true
    sleep 2
  fi

  if [ ! -d "backend/venv" ]; then
    echo "Creating venv and installing requirements..."
    (cd backend && python3 -m venv venv && source venv/bin/activate && pip install -U pip && pip install -r requirements.txt)
  else
    echo "Refreshing requirements..."
    (cd backend && source venv/bin/activate && pip install -r requirements.txt)
  fi

  if [ ! -f "backend/.env" ]; then
    echo "Creating backend/.env for local debug..."
    DEV_SECRET_KEY=$(_gen_secret)
    DEV_FERNET_KEY=$(_gen_fernet)
    cat > backend/.env << EOF
DATABASE_URL=postgresql://postgres:password@127.0.0.1:5432/security_review
REDIS_URL=redis://localhost:6379/0
ENVIRONMENT=development
DEBUG=true
LOG_LEVEL=debug
SKIP_STARTUP_INDEXING=true
APPLY_LEGACY_SCHEMA_ALTERS=true

SECRET_KEY=${DEV_SECRET_KEY}
FERNET_KEY=${DEV_FERNET_KEY}
JWT_ISSUER=security-review-app
JWT_AUDIENCE=security-review-app
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
ALLOW_SELF_REGISTRATION=false

OPENAI_API_KEY=
ANTHROPIC_API_KEY=
GEMINI_API_KEY=
DEFAULT_LLM_PROVIDER=openai
PINECONE_API_KEY=
PINECONE_ENVIRONMENT=

ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
ALLOWED_HOSTS=localhost,127.0.0.1
MAX_FILE_SIZE=50MB
UPLOAD_DIR=./uploads
EOF
    echo "Wrote backend/.env with generated SECRET_KEY and FERNET_KEY."
    echo "Create an admin: cd backend && source venv/bin/activate && python scripts/create_admin.py"
  fi

  echo "Applying Alembic migrations..."
  (
    cd backend
    # shellcheck disable=SC1091
    source venv/bin/activate
    alembic upgrade head
  )

  echo "Starting uvicorn on :8000..."
  (
    cd backend
    # shellcheck disable=SC1091
    source venv/bin/activate
    nohup python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --log-level debug \
      > ../backend.log 2>&1 &
    echo $! > ../backend.pid
  )

  echo "Waiting for /health/live..."
  for i in $(seq 1 45); do
    if curl -sf --connect-timeout 2 http://localhost:8000/health/live >/dev/null 2>&1; then
      echo "Backend is listening"
      break
    fi
    sleep 2
    if [ "$i" -eq 45 ]; then
      echo "Backend did not become ready. Last log lines:"
      tail -30 backend.log || true
      exit 1
    fi
  done

  READY=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health/ready || echo 000)
  if [ "$READY" = "200" ]; then
    echo "Readiness OK"
  else
    echo "Readiness HTTP $READY — check DATABASE_URL / Postgres"
  fi
}

if check_service 8000 "Backend"; then
  echo "Restarting backend..."
  stop_service 8000 "Backend"
  sleep 1
fi

start_backend

echo ""
echo "Backend:     http://localhost:8000"
echo "Liveness:    http://localhost:8000/health/live"
echo "Readiness:   http://localhost:8000/health/ready"
echo "Docs:        http://localhost:8000/docs  (DEBUG=true)"
echo "Metrics:     http://localhost:8000/metrics"
echo "Logs:        tail -f backend.log"
echo "Stop:        ./stop-debug.sh"
echo ""
echo "UI login (after frontend): http://localhost:3000/login"
echo "Token for scripts: POST /api/auth/login/token"
