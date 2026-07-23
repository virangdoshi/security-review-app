#!/bin/bash

# Security Design Review Assistant - Backend Service Launcher

echo "🚀 Starting Security Design Review Assistant Backend Service"
echo ""

# Check if we're in the project root
if [ ! -f "start-backend.sh" ]; then
    echo "📁 Changing to project root directory..."
    cd "$(dirname "$0")"
fi

# Function to check if service is running
check_service() {
    local port=$1
    local service_name=$2
    if lsof -i :$port > /dev/null 2>&1; then
        echo "✅ $service_name is already running on port $port"
        return 0
    else
        echo "❌ $service_name is not running on port $port"
        return 1
    fi
}

# Function to stop service
stop_service() {
    local port=$1
    local service_name=$2
    
    echo "🛑 Stopping $service_name on port $port..."
    
    # Find and kill processes using the port
    local pids=$(lsof -t -i :$port 2>/dev/null)
    if [ -n "$pids" ]; then
        echo "📋 Found processes: $pids"
        kill -TERM $pids 2>/dev/null
        sleep 2
        
        # Force kill if still running
        local remaining_pids=$(lsof -t -i :$port 2>/dev/null)
        if [ -n "$remaining_pids" ]; then
            echo "⚡ Force killing remaining processes: $remaining_pids"
            kill -KILL $remaining_pids 2>/dev/null
            sleep 1
        fi
        
        echo "✅ $service_name stopped successfully"
    else
        echo "ℹ️  No $service_name processes found on port $port"
    fi
}

# Function to start backend service
start_backend() {
    echo "🚀 Starting Backend Service..."
    local PROJECT_ROOT
    PROJECT_ROOT=$(pwd)
    
    # The backend/ tree must exist — we never scaffold a fake app here, since
    # the real app lives under app.main. Fail fast if it's missing so we don't
    # silently start a mock.
    if [ ! -d "backend" ] || [ ! -f "backend/app/main.py" ]; then
        echo "❌ backend/app/main.py not found. This script does not scaffold a mock app."
        echo "   Make sure you are running from the repo root."
        exit 1
    fi
    
    # Check if Python is available
    if ! command -v python3 &> /dev/null; then
        echo "❌ Python3 not found. Please install Python3."
        echo "💡 Install with: sudo apt install python3 python3-pip python3-venv"
        exit 1
    fi
    
    # Check if virtual environment exists
    if [ ! -d "backend/venv" ]; then
        echo "📦 Creating Python virtual environment..."
        cd backend
        python3 -m venv venv
        source venv/bin/activate
        
        echo "📦 Installing backend dependencies..."
        pip install --upgrade pip
        pip install -r requirements.txt
        
        echo "✅ Virtual environment created and dependencies installed"
        cd ..
    else
        echo "📦 Virtual environment already exists"
        cd backend
        source venv/bin/activate
        
        echo "📦 Checking dependencies..."
        pip install -r requirements.txt
        cd ..
    fi
    
    # Create backend environment file if it doesn't exist. We generate a real
    # SECRET_KEY so the backend can boot in dev without manual intervention;
    # production deployments must supply their own via secret store.
    if [ ! -f "backend/.env" ]; then
        echo "📝 Creating backend .env file..."
        cd backend
        DEV_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
        cat > .env << EOF
# Database (local PostgreSQL, port 5432)
DATABASE_URL=postgresql://postgres:password@127.0.0.1:5432/security_review
REDIS_URL=redis://localhost:6379

# Debug Mode Configuration
DEBUG=true
LOG_LEVEL=debug

# LLM Providers (leave blank unless you have keys; users can also supply via Settings)
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
GEMINI_API_KEY=
DEFAULT_LLM_PROVIDER=openai

# Vector Database (optional; set SKIP_STARTUP_INDEXING=true to skip if unset)
PINECONE_API_KEY=
PINECONE_ENVIRONMENT=
SKIP_STARTUP_INDEXING=true

# Security — generated locally; production MUST override via secret store.
SECRET_KEY=${DEV_SECRET_KEY}
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Account provisioning (dev-only; leave false in production)
ALLOW_SELF_REGISTRATION=true

# File Upload
MAX_FILE_SIZE=50MB
UPLOAD_DIR=./uploads
EOF
        cd ..
    fi
    
    # Start backend in background
    echo "🔧 Starting FastAPI backend on port 8000..."
    cd backend
    source venv/bin/activate
    
    # Start backend with debug logging (real app, not the deleted mock).
    nohup python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --log-level debug > ../backend.log 2>&1 &
    BACKEND_PID=$!
    echo "✅ Backend started with PID: $BACKEND_PID"
    
    # Wait for backend to start
    echo "⏳ Waiting for backend to start..."
    sleep 5
    
    # Check if backend is running
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ Backend is healthy and responding"
    else
        echo "⚠️ Backend started but health check failed"
        echo "📋 Checking backend logs..."
        tail -10 ../backend.log
    fi
    
    cd ..
    echo $BACKEND_PID > backend.pid
}

# Main execution
echo "🔍 Checking current service status..."
echo ""

# Check if backend is already running
if check_service 8000 "Backend"; then
    echo "🔄 Backend is already running, restarting..."
    stop_service 8000 "Backend"
    sleep 2
    echo "🚀 Starting backend service..."
    start_backend
else
    echo "🚀 Starting backend service..."
    start_backend
fi

echo ""
echo "📊 Backend Service Status:"
echo "Backend API: http://localhost:8000"
echo "API Documentation: http://localhost:8000/docs"
echo "Health (liveness): http://localhost:8000/health/live"
echo "Health (readiness): http://localhost:8000/health"
echo "Backend Logs: tail -f backend.log"
echo ""
echo "🔍 Quick liveness check:"
echo "curl -sf http://localhost:8000/health/live"
echo ""
echo "🔍 To view backend logs:"
echo "tail -f backend.log"
echo ""
echo "🛑 To stop backend service:"
echo "./stop-debug.sh"
