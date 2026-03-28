#!/usr/bin/env bash
set -euo pipefail

##
## Migrate data from local MySQL to Google Cloud SQL MySQL (via Auth Proxy).
##
## Prerequisites:
##   - Local MySQL running and accessible (or source dump file)
##   - Cloud SQL Auth Proxy running on 127.0.0.1:3306
##   - mysqldump and mysql client installed
##

LOCAL_DB_NAME="${LOCAL_DB_NAME:-security_review}"
LOCAL_DB_USER="${LOCAL_DB_USER:-root}"

CLOUD_DB_NAME="${CLOUD_DB_NAME:-security_review}"
CLOUD_DB_USER="${CLOUD_DB_USER:-user}"
CLOUD_DB_HOST="${CLOUD_DB_HOST:-127.0.0.1}"
CLOUD_DB_PORT="${CLOUD_DB_PORT:-3306}"

BACKUP_FILE="${BACKUP_FILE:-local_security_review_dump.sql}"

echo "🔍 Migrating data to Cloud SQL (MySQL) via Auth Proxy..."
echo "   Local:  ${LOCAL_DB_USER}@localhost:3306/${LOCAL_DB_NAME}"
echo "   Cloud:  ${CLOUD_DB_USER}@${CLOUD_DB_HOST}:${CLOUD_DB_PORT}/${CLOUD_DB_NAME}"
echo "   Backup: ${BACKUP_FILE}"
echo

read -p "Proceed with dump and restore? (y/N) " confirm
if [[ "${confirm:-N}" != "y" && "${confirm:-N}" != "Y" ]]; then
  echo "❌ Migration cancelled."
  exit 1
fi

echo "📦 Dumping local MySQL database..."
mysqldump -h localhost -P 3306 -u "${LOCAL_DB_USER}" -p "${LOCAL_DB_NAME}" > "${BACKUP_FILE}"
echo "✅ Local dump written to ${BACKUP_FILE}"

echo
echo "🚀 Restoring into Cloud SQL (via Auth Proxy)..."
mysql -h "${CLOUD_DB_HOST}" -P "${CLOUD_DB_PORT}" -u "${CLOUD_DB_USER}" -p "${CLOUD_DB_NAME}" < "${BACKUP_FILE}"

echo "✅ Migration completed successfully."

