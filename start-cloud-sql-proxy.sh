#!/usr/bin/env bash
# Start Cloud SQL Auth Proxy for a MySQL instance.
# Requires: Cloud SQL Auth Proxy binary and a service account JSON key.
#
# Usage:
#   CLOUD_SQL_INSTANCE=PROJECT:REGION:INSTANCE ./start-cloud-sql-proxy.sh
#   CLOUD_SQL_INSTANCE=... CLOUD_SQL_CREDENTIALS=/path/to/key.json ./start-cloud-sql-proxy.sh
#
# Then connect with DATABASE_URL=mysql+pymysql://user:...@127.0.0.1:3306/security_review

set -euo pipefail

INSTANCE="${CLOUD_SQL_INSTANCE:-}"
PORT="${CLOUD_SQL_PROXY_PORT:-3306}"
CREDENTIALS="${CLOUD_SQL_CREDENTIALS:-./service-account.json}"

if [[ -z "$INSTANCE" ]]; then
  echo "CLOUD_SQL_INSTANCE is required (format: PROJECT:REGION:INSTANCE)."
  echo "Example: CLOUD_SQL_INSTANCE=my-project:us-central1:my-instance ./start-cloud-sql-proxy.sh"
  exit 1
fi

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
