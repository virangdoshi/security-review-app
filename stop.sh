#!/bin/bash
# Security Design Review Assistant — Docker Compose stop

set -euo pipefail

cd "$(dirname "$0")"

echo "Stopping Docker Compose stack..."
docker compose down

echo "Done. Local debug processes (if any) are unchanged — use ./stop-debug.sh for those."
