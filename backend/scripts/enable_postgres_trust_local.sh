#!/usr/bin/env bash
# One-time setup: allow local Postgres connections with no password (trust auth).
# Run once: sudo ./enable_postgres_trust_local.sh
# Then run the migration: python copy_postgres_to_cloud_sql.py

set -e
PG_HBA="${1:-/etc/postgresql/16/main/pg_hba.conf}"
TRUST_LINE="host	all	all	127.0.0.1/32	trust"

if [ ! -f "$PG_HBA" ]; then
  echo "pg_hba.conf not found at $PG_HBA"
  echo "Try: sudo $0 /etc/postgresql/16/main/pg_hba.conf"
  exit 1
fi

if grep -q "127.0.0.1/32.*trust" "$PG_HBA"; then
  echo "Trust for 127.0.0.1 already present in $PG_HBA"
else
  echo "Adding: $TRUST_LINE"
  echo "$TRUST_LINE" >> "$PG_HBA"
fi

echo "Reloading PostgreSQL..."
systemctl reload postgresql 2>/dev/null || service postgresql reload 2>/dev/null || pg_ctl reload -D /etc/postgresql/16/main 2>/dev/null || true
echo "Done. You can run the migration with no password now."
