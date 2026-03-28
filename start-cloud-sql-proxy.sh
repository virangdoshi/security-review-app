#!/usr/bin/env bash
# Start Cloud SQL Auth Proxy for the security_review database.
# Requires: Cloud SQL Auth Proxy binary and a service account JSON key.
#
# Usage:
#   ./start-cloud-sql-proxy.sh
#   CLOUD_SQL_CREDENTIALS=/path/to/key.json ./start-cloud-sql-proxy.sh
#
# Then connect with DATABASE_URL=mysql+pymysql://user:...@127.0.0.1:3306/security_review

set -euo pipefail

INSTANCE="gen-lang-client-0110537579:us-central1:free-trial-first-project"
PORT="${CLOUD_SQL_PROXY_PORT:-3306}"
CREDENTIALS="${CLOUD_SQL_CREDENTIALS:-./service-account.json}"

if [[ ! -f "$CREDENTIALS" ]]; then
  echo "Credentials file not found: $CREDENTIALS"
  echo "Set CLOUD_SQL_CREDENTIALS to your service account JSON key path."
  exit 1
fi

PROXY_BIN="cloud-sql-proxy"
if ! command -v "$PROXY_BIN" &>/dev/null; then
  echo "Cloud SQL Auth Proxy not found. Install from:"
  echo "  https://cloud.google.com/sql/docs/postgres/connect-auth-proxy#install"
  exit 1
fi

echo "Starting Cloud SQL Auth Proxy: $INSTANCE on port $PORT (MySQL)"
echo "Connect with: mysql+pymysql://user:...@127.0.0.1:$PORT/security_review"
exec "$PROXY_BIN" "$INSTANCE" --port="$PORT" --credentials-file="$CREDENTIALS"
