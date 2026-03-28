#!/bin/bash

# Security Design Review Assistant - Debug Mode Stop Script

echo "🛑 Stopping Security Design Review Assistant (Debug Mode)"
echo ""

# Check if we're in the project root
if [ ! -f "stop-debug.sh" ]; then
    echo "📁 Changing to project root directory..."
    cd "$(dirname "$0")"
fi

# Function to stop service by port
stop_service() {
    local port=$1
    local service_name=$2
    
    if lsof -i :$port > /dev/null 2>&1; then
        echo "🛑 Stopping $service_name (port $port)..."
        lsof -ti :$port | xargs kill -TERM
        sleep 2
        
        # Force kill if still running
        if lsof -i :$port > /dev/null 2>&1; then
            echo "⚠️ Force stopping $service_name..."
            lsof -ti :$port | xargs kill -KILL
        fi
        
        echo "✅ $service_name stopped"
    else
        echo "ℹ️ $service_name is not running on port $port"
    fi
}

# Function to stop backend by PID
stop_backend() {
    if [ -f "backend.pid" ]; then
        BACKEND_PID=$(cat backend.pid)
        if kill -0 $BACKEND_PID 2>/dev/null; then
            echo "🛑 Stopping backend (PID: $BACKEND_PID)..."
            kill -TERM $BACKEND_PID
            sleep 2
            
            # Force kill if still running
            if kill -0 $BACKEND_PID 2>/dev/null; then
                echo "⚠️ Force stopping backend..."
                kill -KILL $BACKEND_PID
            fi
            
            echo "✅ Backend stopped"
        else
            echo "ℹ️ Backend PID $BACKEND_PID is not running"
        fi
        rm -f backend.pid
    else
        echo "ℹ️ Backend PID file not found"
    fi
}

# Stop services
echo "🔍 Checking running services..."

# Stop backend by PID first (more reliable)
stop_backend

# Stop Cloud SQL Auth Proxy if start-debug.sh recorded its PID
if [ -f "cloud-sql-proxy.pid" ]; then
    PROXY_PID=$(cat cloud-sql-proxy.pid)
    if kill -0 "$PROXY_PID" 2>/dev/null; then
        echo "🛑 Stopping Cloud SQL Auth Proxy (PID: $PROXY_PID)..."
        kill -TERM "$PROXY_PID" 2>/dev/null || true
        sleep 1
        if kill -0 "$PROXY_PID" 2>/dev/null; then
            echo "⚠️ Force stopping Cloud SQL Auth Proxy..."
            kill -KILL "$PROXY_PID" 2>/dev/null || true
        fi
        echo "✅ Cloud SQL Auth Proxy stopped"
    else
        echo "ℹ️ Cloud SQL proxy PID $PROXY_PID is not running"
    fi
    rm -f cloud-sql-proxy.pid
fi

# Stop any remaining services by port
stop_service 8000 "Backend"
stop_service 3000 "Frontend"

# Clean up any remaining processes
echo ""
echo "🧹 Cleaning up remaining processes..."

# Kill any remaining uvicorn processes
pkill -f "uvicorn main:app" 2>/dev/null && echo "✅ Cleaned up uvicorn processes"

# Kill any remaining next processes
pkill -f "next dev" 2>/dev/null && echo "✅ Cleaned up Next.js processes"

# Clean up log files if they exist
if [ -f "backend.log" ]; then
    echo "📝 Backend log file: backend.log"
    echo "   To view logs: tail -f backend.log"
    echo "   To clean logs: rm backend.log"
fi

echo ""
echo "✅ All services stopped successfully!"
echo ""
echo "🔍 Service Status:"
lsof -i :3000 2>/dev/null || echo "❌ Port 3000: Free (Frontend)"
lsof -i :8000 2>/dev/null || echo "❌ Port 8000: Free (Backend)"
echo ""
echo "🚀 To restart services, run: ./start-debug.sh"
