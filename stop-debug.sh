#!/bin/bash
# Security Design Review Assistant — stop local debug processes

set -euo pipefail

cd "$(dirname "$0")"

echo "Stopping Security Design Review Assistant (debug mode)"
echo ""

stop_service() {
  local port=$1
  local service_name=$2

  if lsof -i :"$port" >/dev/null 2>&1; then
    echo "Stopping $service_name (port $port)..."
    lsof -ti :"$port" | xargs kill -TERM 2>/dev/null || true
    sleep 2
    if lsof -i :"$port" >/dev/null 2>&1; then
      echo "Force stopping $service_name..."
      lsof -ti :"$port" | xargs kill -KILL 2>/dev/null || true
    fi
    echo "$service_name stopped"
  else
    echo "$service_name not running on port $port"
  fi
}

stop_backend() {
  local pid_file=""
  if [ -f "backend.pid" ]; then
    pid_file="backend.pid"
  elif [ -f "backend/backend.pid" ]; then
    pid_file="backend/backend.pid"
  fi
  if [ -n "$pid_file" ]; then
    BACKEND_PID=$(cat "$pid_file")
    if kill -0 "$BACKEND_PID" 2>/dev/null; then
      echo "Stopping backend (PID: $BACKEND_PID)..."
      kill -TERM "$BACKEND_PID" 2>/dev/null || true
      sleep 2
      if kill -0 "$BACKEND_PID" 2>/dev/null; then
        kill -KILL "$BACKEND_PID" 2>/dev/null || true
      fi
      echo "Backend stopped"
    else
      echo "Backend PID $BACKEND_PID is not running"
    fi
    rm -f "$pid_file"
  else
    echo "Backend PID file not found"
  fi
}

echo "Checking running services..."
stop_backend
stop_service 8000 "Backend"
stop_service 3000 "Frontend"

echo ""
echo "Cleaning leftover processes..."
pkill -f "uvicorn.*app.main:app" 2>/dev/null && echo "Cleaned uvicorn" || true
pkill -f "next dev" 2>/dev/null && echo "Cleaned Next.js" || true

if [ -f "backend.log" ]; then
  echo "Backend log kept at backend.log (tail -f backend.log / rm backend.log)"
fi

echo ""
echo "Debug services stopped."
echo "Port 3000: $(lsof -i :3000 >/dev/null 2>&1 && echo busy || echo free)"
echo "Port 8000: $(lsof -i :8000 >/dev/null 2>&1 && echo busy || echo free)"
echo ""
echo "Restart debug:  ./start-debug.sh"
echo "Stop Compose:   ./stop.sh"
