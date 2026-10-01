#!/usr/bin/env bash
# Minimal production smoke: live + ready probes (and optional UI origin).
# Usage:
#   BACKEND_URL=http://127.0.0.1:8000 ./backend/scripts/smoke.sh
#   FRONTEND_URL=http://127.0.0.1:3000 BACKEND_URL=http://127.0.0.1:8000 ./backend/scripts/smoke.sh

set -euo pipefail

BACKEND_URL="${BACKEND_URL:-http://127.0.0.1:8000}"
FRONTEND_URL="${FRONTEND_URL:-}"
TIMEOUT="${TIMEOUT:-10}"

fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { echo "PASS: $*"; }

curl -fsS -m "$TIMEOUT" "$BACKEND_URL/health/live" | grep -q '"status"' \
  || fail "GET $BACKEND_URL/health/live"
pass "live"

ready="$(curl -fsS -m "$TIMEOUT" -w '\n%{http_code}' "$BACKEND_URL/health/ready" || true)"
ready_body="$(printf '%s' "$ready" | sed '$d')"
ready_code="$(printf '%s' "$ready" | tail -n1)"
echo "$ready_body" | grep -q '"status"' || fail "GET $BACKEND_URL/health/ready body"
if [ "$ready_code" != "200" ]; then
  fail "GET $BACKEND_URL/health/ready returned HTTP $ready_code (body: $ready_body)"
fi
echo "$ready_body" | grep -q '"status":"healthy"' \
  || echo "$ready_body" | grep -q '"status": "healthy"' \
  || fail "ready status not healthy: $ready_body"
pass "ready"

if [ -n "$FRONTEND_URL" ]; then
  curl -fsS -m "$TIMEOUT" -o /dev/null "$FRONTEND_URL/" || fail "GET $FRONTEND_URL/"
  pass "frontend"
fi

echo "Smoke OK against $BACKEND_URL"
