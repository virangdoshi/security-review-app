#!/bin/sh
set -e
PORT="${PORT:-8000}"
WORKERS="${UVICORN_WORKERS:-1}"
ENV_NAME="$(echo "${ENVIRONMENT:-development}" | tr '[:upper:]' '[:lower:]')"

# Apply schema migrations before serving traffic (prod / compose).
# SKIP_ALEMBIC is a local/dev escape hatch only — refused in production-like envs.
if [ "${SKIP_ALEMBIC:-false}" = "true" ] || [ "${SKIP_ALEMBIC:-false}" = "1" ]; then
  case "$ENV_NAME" in
    production|prod|staging)
      echo "ERROR: SKIP_ALEMBIC is not allowed when ENVIRONMENT=${ENV_NAME}."
      exit 1
      ;;
    *)
      echo "WARNING: SKIP_ALEMBIC set; skipping alembic upgrade head (${ENV_NAME})."
      ;;
  esac
else
  if command -v alembic >/dev/null 2>&1; then
    echo "Running alembic upgrade head..."
    if ! alembic upgrade head; then
      case "$ENV_NAME" in
        production|prod|staging)
          echo "ERROR: alembic upgrade head failed in ${ENV_NAME}; refusing to start."
          exit 1
          ;;
        *)
          echo "WARNING: alembic upgrade failed (continuing in ${ENV_NAME}; init_db may bridge schema)"
          ;;
      esac
    fi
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
