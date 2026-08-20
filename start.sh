#!/bin/bash
# Security Design Review Assistant — Docker Compose startup

set -euo pipefail

cd "$(dirname "$0")"

echo "Starting Security Design Review Assistant (Docker Compose)"
echo ""

if [ ! -f .env ]; then
  echo "Creating .env from .env.example..."
  cp .env.example .env
  echo ""
  echo "Edit .env before continuing. Minimum for a useful stack:"
  echo "  SECRET_KEY          (≥32 chars)"
  echo "  FERNET_KEY          (Fernet key — see .env.example)"
  echo "  OPENAI_API_KEY / GEMINI_API_KEY / ANTHROPIC_API_KEY (at least one)"
  echo "  ALLOW_SELF_REGISTRATION=false"
  echo ""
  echo "Then re-run: ./start.sh"
  exit 1
fi

# Soft checks — warn, do not fail (operators may use Settings UI for LLM keys)
if ! grep -qE '^SECRET_KEY=.+' .env 2>/dev/null; then
  echo "Warning: SECRET_KEY looks empty in .env"
fi
if ! grep -qE '^FERNET_KEY=.+' .env 2>/dev/null; then
  echo "Warning: FERNET_KEY looks empty in .env (credential encryption needs it)"
fi

echo "Starting services with Docker Compose..."
docker compose up -d

echo "Waiting for services..."
sleep 8

echo "Service status:"
docker compose ps

echo ""
echo "Frontend (use this origin for cookies): http://localhost:3000/login"
echo "Backend API:                            http://localhost:8000"
echo "Liveness:                               http://localhost:8000/health/live"
echo "Readiness:                              http://localhost:8000/health/ready"
echo "API docs (DEBUG=true):                  http://localhost:8000/docs"
echo "Prometheus metrics:                     http://localhost:8000/metrics"
echo ""
echo "Alembic runs on backend container start (docker-entrypoint.sh)."
echo "Logs:  docker compose logs -f"
echo "Stop:  ./stop.sh   (or: docker compose down)"
