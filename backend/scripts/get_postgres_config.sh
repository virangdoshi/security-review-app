#!/usr/bin/env bash
# Run this locally to get PostgreSQL configuration and connection details.
# Usage: ./get_postgres_config.sh
# Or with sudo for pg_hba/postgresql.conf: sudo ./get_postgres_config.sh

set -e

echo "=== PostgreSQL client ==="
which psql && psql --version || echo "psql not found"

echo ""
echo "=== Server reachability ==="
pg_isready -h 127.0.0.1 -p 5432 2>&1 || true
pg_isready 2>&1 || true

echo ""
echo "=== Port and listen (from postgresql.conf) ==="
if [ -r /etc/postgresql/16/main/postgresql.conf ]; then
  grep -E "^(port|listen_addresses)" /etc/postgresql/16/main/postgresql.conf 2>/dev/null || true
elif [ -n "$(ls /etc/postgresql/*/main/postgresql.conf 2>/dev/null)" ]; then
  grep -E "^(port|listen_addresses)" /etc/postgresql/*/main/postgresql.conf 2>/dev/null || true
else
  echo "Cannot read postgresql.conf (run with sudo or as postgres user)"
fi

echo ""
echo "=== pg_hba.conf (auth methods for local/TCP) ==="
if [ -r /etc/postgresql/16/main/pg_hba.conf ]; then
  grep -E "^\s*(local|host)" /etc/postgresql/16/main/pg_hba.conf 2>/dev/null || true
elif [ -n "$(ls /etc/postgresql/*/main/pg_hba.conf 2>/dev/null)" ]; then
  grep -E "^\s*(local|host)" /etc/postgresql/*/main/pg_hba.conf 2>/dev/null || true
else
  echo "Cannot read pg_hba.conf (run with sudo or as postgres user)"
fi

echo ""
echo "=== Connection test (TCP, user postgres, no password) ==="
PGPASSWORD= psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -t -c "SELECT 'TCP OK';" 2>&1 || true

echo ""
echo "=== Connection test (socket, user postgres) ==="
psql -h /var/run/postgresql -p 5432 -U postgres -d postgres -t -c "SELECT 'Socket OK';" 2>&1 || true

echo ""
echo "=== Databases (if connected) ==="
PGPASSWORD= psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -t -A -c "\l" 2>/dev/null | head -20 || \
psql -h /var/run/postgresql -U postgres -d postgres -t -A -c "\l" 2>/dev/null | head -20 || \
echo "Could not list databases (need valid connection)"

echo ""
echo "=== Suggested SOURCE_DATABASE_URL ==="
echo "  If TCP with no password works: postgresql://postgres@127.0.0.1:5432/security_review"
echo "  If socket works as postgres:    postgresql://postgres@/security_review (and run copy script as: sudo -u postgres python copy_postgres_to_cloud_sql.py)"
echo "  If TCP needs password:          postgresql://postgres:YOUR_PASSWORD@127.0.0.1:5432/security_review"
