#!/bin/sh
set -e
PORT="${PORT:-8000}"
WORKERS="${UVICORN_WORKERS:-1}"

# Apply schema migrations before serving traffic (prod / compose).
if [ "${SKIP_ALEMBIC:-false}" != "true" ] && [ "${SKIP_ALEMBIC:-false}" != "1" ]; then
  if command -v alembic >/dev/null 2>&1; then
    echo "Running alembic upgrade head..."
    alembic upgrade head || echo "WARNING: alembic upgrade failed (continuing; init_db may bridge schema)"
  fi
fi

if [ "${DEV_RELOAD:-false}" = "true" ] || [ "${DEV_RELOAD:-false}" = "1" ]; then
  exec uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --reload
fi

if [ "$WORKERS" -gt 1 ] 2>/dev/null; then
  exec gunicorn app.main:app \
    -k uvicorn.workers.UvicornWorker \
    -b "0.0.0.0:${PORT}" \
    --workers "$WORKERS" \
    --timeout "${GUNICORN_TIMEOUT:-120}" \
    --graceful-timeout "${GUNICORN_GRACEFUL_TIMEOUT:-30}" \
    --access-logfile - \
    --error-logfile -
else
  exec uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
fi
