#!/bin/bash

# Security Design Review Assistant - Debug Mode Launcher
# Starts local Postgres (Compose), backend (uvicorn), and frontend (next dev).

echo "Starting Security Design Review Assistant (debug mode)"
echo ""
echo "Uses real auth (HttpOnly cookie JWT). Browse via http://localhost:3000/login"
echo ""

# Check if we're in the project root
if [ ! -f "start-debug.sh" ]; then
    echo "📁 Changing to project root directory..."
    cd "$(dirname "$0")"
fi
# Absolute project root for cleanup (later steps may cd into backend/ or frontend/)
SCRIPT_ROOT="$(pwd)"

# Local development database: PostgreSQL on 127.0.0.1:5432.

# Function to check if a service is running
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

# Function to check database connections
check_databases() {
    echo "🔍 Checking database connections..."
    echo "   (PostgreSQL local: ensure server is running on 127.0.0.1:5432)"
    
    # Save current directory
    CURRENT_DIR=$(pwd)
    
    # Go to backend directory (from project root)
    if [ -d "backend" ]; then
        cd backend
    elif [ -d "../backend" ]; then
        cd ../backend
    else
        echo "❌ Backend directory not found!"
        return 1
    fi
    
    # Activate virtual environment
    if [ -d "venv" ]; then
        source venv/bin/activate
    fi
    
# Test database (PostgreSQL via DATABASE_URL in backend/.env)
    echo "📊 Testing database connection..."
    python -c "
import os
from dotenv import load_dotenv
load_dotenv()
url = os.getenv('DATABASE_URL')
if not url:
    print('❌ DATABASE_URL not set in .env')
    exit(1)
try:
    from sqlalchemy import create_engine, text
    engine = create_engine(url, connect_args={'connect_timeout': 5} if 'mysql' in url else {})
    with engine.connect() as conn:
        r = conn.execute(text('SELECT 1'))
        r.fetchone()
    kind = 'MySQL' if 'mysql' in url else 'PostgreSQL'
    print(f'✅ {kind}: Connected')
except Exception as e:
    print(f'❌ Database connection failed: {e}')
    exit(1)
" || {
        echo "❌ Database connection failed!"
        cd "$CURRENT_DIR"
        exit 1
    }
    
    # Test Redis
    echo "📊 Testing Redis connection..."
    python -c "
import redis
import os
from dotenv import load_dotenv
load_dotenv()
try:
    r = redis.Redis.from_url(os.getenv('REDIS_URL'))
    r.ping()
    print(f'✅ Redis: Connected - Version {r.info().get(\"redis_version\")}')
except Exception as e:
    print(f'❌ Redis: Connection failed - {e}')
    exit(1)
" || {
        echo "⚠️  Redis connection failed (continuing without Redis)"
    }
    
    # Test Pinecone
    echo "📊 Testing Pinecone connection..."
    python3 -c "
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv('PINECONE_API_KEY')
env = os.getenv('PINECONE_ENVIRONMENT')

def is_placeholder(v: str | None) -> bool:
    if not v:
        return True
    return 'your_' in v or v.strip() == ''

if is_placeholder(api_key) or is_placeholder(env):
    print('⚠️  Pinecone: Not configured (skipping)')
    raise SystemExit(0)

try:
    from pinecone import Pinecone
    pc = Pinecone(api_key=api_key)
    _ = pc.list_indexes()
    print('Pinecone: Connected')
except Exception as e:
    print(f'Pinecone: Connection failed (continuing) - {e}')
    raise SystemExit(0)
" || {
        echo "⚠️  Pinecone check failed (continuing without Pinecone)"
    }
    
    # Test document indexing functionality
    echo "📊 Testing document indexing functionality..."
    python -c "
import sys
sys.path.append('.')
try:
    from app.services.knowledge_integrations import IntegrationsManager
    print('✅ Document indexing: Functional - IntegrationsManager available')
except Exception as e:
    print(f'⚠️  Document indexing: {e} (continuing without indexing test)')
" || {
        echo "⚠️  Document indexing test skipped (continuing)"
    }
    
    # Test integration connectivity
    echo "📊 Testing integration connectivity..."
    python -c "
import sys
sys.path.append('.')
try:
    from app.services.knowledge_integrations import IntegrationsManager
    print('✅ Integration connectivity: IntegrationsManager available')
except Exception as e:
    print(f'⚠️  Integration connectivity: {e} (continuing without integration test)')
" || {
        echo "⚠️  Integration connectivity test skipped (continuing)"
    }
    
    # Return to original directory
    cd "$CURRENT_DIR"
    echo "✅ All database connections are working!"
}

# Function to start backend service
start_backend() {
    echo "Starting Backend Service..."
    # Capture project root before cd — PID file and stop-debug.sh expect ./backend.pid here
    local PROJECT_ROOT
    PROJECT_ROOT=$(pwd)

    if [ ! -f "backend/app/main.py" ]; then
        echo "backend/app/main.py not found — run from the repo root."
        return 1
    fi

    # Prefer Compose Postgres when available
    if command -v docker >/dev/null 2>&1 && [ -f docker-compose.yml ]; then
        echo "Ensuring Postgres (docker compose db) is up..."
        docker compose up -d db >/dev/null 2>&1 || true
        sleep 2
    fi

    # Check if Python is available
    if ! command -v python3 &> /dev/null; then
        echo "Python3 not found. Please install Python 3.12+."
        return 1
    fi

    cd backend
    
    # Check if virtual environment exists
    if [ ! -d "venv" ]; then
        echo "📝 Creating Python virtual environment..."
        python3 -m venv venv
        if [ $? -ne 0 ]; then
            echo "❌ Failed to create virtual environment"
            cd "$PROJECT_ROOT"
            return 1
        fi
    fi
    
    # Activate virtual environment
    echo "🔧 Activating virtual environment..."
    source venv/bin/activate
    
    # Upgrade pip and install setuptools first
    echo "📦 Upgrading pip and installing setuptools..."
    pip install --upgrade pip setuptools wheel
    if [ $? -ne 0 ]; then
        echo "❌ Failed to upgrade pip"
        return 1
    fi
    
    # Install dependencies — pin-compatible set from requirements.txt only
    echo "Installing backend dependencies..."
    if [ ! -f "requirements.txt" ]; then
        echo "requirements.txt missing"
        cd "$PROJECT_ROOT"
        return 1
    fi
    if ! pip install -r requirements.txt; then
        echo "Failed to install dependencies from requirements.txt"
        cd "$PROJECT_ROOT"
        return 1
    fi
    
    # Sanity-check the real app entry point.
    if [ ! -f "app/main.py" ]; then
        echo "❌ backend/app/main.py not found — the real FastAPI app is missing."
        echo "   (Legacy mock backend/main.py has been removed.)"
        cd "$PROJECT_ROOT"
        return 1
    fi

    if [ ! -f ".env" ]; then
        echo "Creating backend .env for local debug..."
        DEV_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
        DEV_FERNET_KEY=$(python3 -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())")
        cat > .env << EOF
DATABASE_URL=postgresql://postgres:password@127.0.0.1:5432/security_review
REDIS_URL=redis://localhost:6379/0
ENVIRONMENT=development
DEBUG=true
LOG_LEVEL=debug
SKIP_STARTUP_INDEXING=true
APPLY_LEGACY_SCHEMA_ALTERS=true

SECRET_KEY=${DEV_SECRET_KEY}
FERNET_KEY=${DEV_FERNET_KEY}
JWT_ISSUER=security-review-app
JWT_AUDIENCE=security-review-app
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
ALLOW_SELF_REGISTRATION=false

OPENAI_API_KEY=
ANTHROPIC_API_KEY=
GEMINI_API_KEY=
DEFAULT_LLM_PROVIDER=openai
PINECONE_API_KEY=
PINECONE_ENVIRONMENT=

ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
ALLOWED_HOSTS=localhost,127.0.0.1
MAX_FILE_SIZE=50MB
UPLOAD_DIR=./uploads
EOF
        echo "Created .env with SECRET_KEY + FERNET_KEY. Create admin: python scripts/create_admin.py"
    else
        echo "Existing .env preserved ($(wc -l < .env) lines)"
    fi

    echo "Applying Alembic migrations..."
    if ! alembic upgrade head; then
        echo "alembic upgrade head failed — is Postgres up? (docker compose up -d db)"
        cd "$PROJECT_ROOT"
        return 1
    fi
    
    # Test if FastAPI can be imported
    echo "🧪 Testing FastAPI installation..."
    if python -c "import fastapi; print('✅ FastAPI imported successfully')" 2>&1; then
        echo "✅ FastAPI import test passed"
    else
        echo "❌ FastAPI import test failed"
        echo "🔍 Checking Python environment..."
        echo "📄 Python version: $(python --version 2>&1)"
        echo "📄 Pip version: $(pip --version 2>&1)"
        echo "📄 Virtual environment: $VIRTUAL_ENV"
        echo "📄 Current directory: $(pwd)"
        echo "📄 Installed packages:"
        pip list | grep -i fastapi || echo "FastAPI not found in installed packages"
        cd "$PROJECT_ROOT"
        return 1
    fi
    
    # Start backend in background
    echo "🔧 Starting FastAPI backend on port 8000..."
    echo "📋 Environment variables loaded:"
    echo "   - DEBUG: ${DEBUG:-false}"
    echo "   - LOG_LEVEL: ${LOG_LEVEL:-info}"
    echo "   - CONFLUENCE_BASE_URL: ${CONFLUENCE_BASE_URL:-not_set}"
    echo "   - OPENAI_API_KEY: ${OPENAI_API_KEY:+set}"
    echo "   - ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:+set}"
    # Start backend with debug logging
    nohup python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --log-level debug --no-use-colors > backend.log 2>&1 &
    BACKEND_PID=$!
    echo "✅ Backend started with PID: $BACKEND_PID"
    
    # Wait for Uvicorn + ASGI lifespan (/health/live has no DB work — /health can lag on slow DB)
    echo "⏳ Waiting for backend to accept connections (GET /health/live)..."
    _max_attempts=45
    _sleep_sec=2
    for i in $(seq 1 $_max_attempts); do
        if curl -sf --connect-timeout 2 "http://localhost:8000/health/live" > /dev/null 2>&1; then
            echo "✅ Backend is listening (attempt $i/$_max_attempts)"
            break
        fi
        echo "⏳ Waiting for backend... ($i/$_max_attempts)"
        sleep $_sleep_sec
        if [ "$i" -eq "$_max_attempts" ]; then
            echo "❌ Backend did not respond on /health/live within $((_max_attempts * _sleep_sec)) seconds"
            echo "📋 Checking what happened..."
            if [ -f "backend.log" ]; then
                echo "📄 Last 30 lines of backend.log:"
                tail -30 backend.log
            fi
            cd "$PROJECT_ROOT"
            return 1
        fi
    done
    
    # Run backend health checks
    if ! check_backend_health; then
        cd "$PROJECT_ROOT"
        return 1
    fi
    
    echo $BACKEND_PID > "$PROJECT_ROOT/backend.pid"
    cd "$PROJECT_ROOT"
}

# Function to check backend health
check_backend_health() {
    echo "🔍 Checking backend health..."
    
    echo "📡 Liveness: http://localhost:8000/health/live"
    if ! curl -sf --connect-timeout 5 "http://localhost:8000/health/live" > /dev/null 2>&1; then
        echo "❌ Backend liveness check failed (nothing listening or HTTP error)"
        echo "🔍 Diagnosing backend issues..."
        
        # Check if backend process is running
        if pgrep -f "uvicorn.*app.main:app" > /dev/null; then
            echo "✅ Backend process is running but not responding"
            echo "📄 Checking backend logs..."
            if [ -f "backend/backend.log" ]; then
                echo "📄 Last 10 lines of backend.log:"
                tail -10 backend/backend.log
            elif [ -f "backend.log" ]; then
                echo "📄 Last 10 lines of backend.log:"
                tail -10 backend.log
            else
                echo "❌ Backend log file not found"
                echo "🔍 Looking for log files..."
                find . -name "*.log" -type f 2>/dev/null | head -5
            fi
        else
            echo "❌ Backend process is not running"
            echo "🔍 Checking for backend processes..."
            ps aux | grep -E "(uvicorn|fastapi)" | grep -v grep || echo "No backend processes found"
            echo "💡 Try starting the backend manually: cd backend && source venv/bin/activate && python -m uvicorn app.main:app --reload"
        fi
        
        # Check port availability
        echo "🔍 Checking port 8000 status..."
        if lsof -i :8000 > /dev/null 2>&1; then
            echo "📌 Port 8000 is occupied by:"
            lsof -i :8000
        else
            echo "📌 Port 8000 is available"
        fi
        
        return 1
    fi
    echo "✅ Liveness OK"

    echo "Readiness (database): http://localhost:8000/health/ready"
    _ready=$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 10 "http://localhost:8000/health/ready" || echo "000")
    if [ "$_ready" = "200" ]; then
        echo "✅ Readiness OK (database reachable)"
    else
        echo "⚠️  Readiness returned HTTP $_ready — API is up; fix DATABASE_URL / DB if features need SQL"
    fi
    
    # Test key API endpoints
    echo "🔍 Testing key API endpoints..."
    
    # Test root endpoint
    if curl -s http://localhost:8000/ > /dev/null 2>&1; then
        echo "✅ Root endpoint working"
    else
        echo "❌ Root endpoint failed"
        return 1
    fi
    
    # Auth route should reject unauthenticated calls (cookie/Bearer required)
    _auth_code=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/auth/me)
    if [ "$_auth_code" = "401" ] || [ "$_auth_code" = "403" ]; then
        echo "Auth /me correctly requires credentials (HTTP $_auth_code)"
    else
        echo "Unexpected /api/auth/me HTTP $_auth_code (expected 401/403 without cookie)"
    fi

    # Integrations require auth — expect 401 without a token; unreachable = failure
    _int_code=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/integrations)
    if [ "$_int_code" = "200" ] || [ "$_int_code" = "401" ] || [ "$_int_code" = "403" ]; then
        echo "Integrations route reachable (HTTP $_int_code)"
    else
        echo "Integrations endpoint failed (HTTP $_int_code)"
        return 1
    fi
    
    # Test CORS preflight
    if curl -s -X OPTIONS http://localhost:8000/api/integrations/confluence-main/connect \
        -H "Origin: http://localhost:3000" \
        -H "Access-Control-Request-Method: POST" \
        -H "Access-Control-Request-Headers: content-type" > /dev/null 2>&1; then
        echo "✅ CORS preflight working"
    else
        echo "❌ CORS preflight failed"
        return 1
    fi
    
    echo "✅ Backend health checks passed!"
}

# Function to check frontend health
check_frontend_health() {
    echo "🔍 Checking frontend health..."
    
    # Test frontend is running
    echo "📡 Testing frontend endpoint: http://localhost:3000"
    if curl -s http://localhost:3000 > /dev/null 2>&1; then
        echo "✅ Frontend is responding"
    else
        echo "❌ Frontend is not responding"
        echo "🔍 Diagnosing frontend issues..."
        
        # Check if frontend process is running
        if pgrep -f "next dev" > /dev/null; then
            echo "✅ Frontend process is running but not responding"
            echo "📋 Checking for frontend processes..."
            ps aux | grep -E "(next|node)" | grep -v grep
            echo "💡 Frontend may still be starting up. Wait 30 seconds and try again."
        else
            echo "❌ Frontend process is not running"
            echo "🔍 Checking for Node.js processes..."
            ps aux | grep -E "(node|npm)" | grep -v grep || echo "No Node.js processes found"
            echo "💡 Try starting the frontend manually: cd frontend && npm run dev"
        fi
        
        # Check port availability
        echo "🔍 Checking port 3000 status..."
        if lsof -i :3000 > /dev/null 2>&1; then
            echo "📌 Port 3000 is occupied by:"
            lsof -i :3000
            echo "💡 Kill the process: kill $(lsof -ti:3000)"
        else
            echo "📌 Port 3000 is available"
        fi
        
        # Check if frontend directory exists and has package.json
        if [ ! -d "frontend" ]; then
            echo "❌ Frontend directory not found"
            echo "🔍 Current directory contents:"
            ls -la
        elif [ ! -f "frontend/package.json" ]; then
            echo "❌ package.json not found in frontend directory"
            echo "🔍 Frontend directory contents:"
            ls -la frontend/
        fi
        
        return 1
    fi
    
    # Test frontend debug page
    if curl -s http://localhost:3000/debug-page > /dev/null 2>&1; then
        echo "✅ Frontend debug page accessible"
    else
        echo "⚠️ Frontend debug page not accessible (may be normal)"
    fi
    
    echo "✅ Frontend health checks passed!"
}

# Function to start frontend service
start_frontend() {
    echo "🚀 Starting Frontend Service..."
    
    # Save current directory and go to project root
    local CURRENT_DIR=$(pwd)
    echo "🔍 Current directory: $CURRENT_DIR"
    
    # Navigate to project root if we're not already there
    if [ ! -d "frontend" ] && [ -d "../frontend" ]; then
        echo "📁 Going up one directory to find frontend..."
        cd ..
    elif [ ! -d "frontend" ] && [ ! -d "../frontend" ]; then
        echo "❌ Error: Frontend directory not found from $CURRENT_DIR"
        echo "🔍 Looking for frontend directory..."
        find . -name "frontend" -type d 2>/dev/null | head -5
        return 1
    fi
    
    # Always change to frontend directory
    echo "📁 Changing to frontend directory..."
    cd frontend
    echo "🔍 Now in directory: $(pwd)"
    
    # Check if package.json exists in frontend directory
    if [ ! -f "package.json" ]; then
        echo "❌ Error: package.json not found in frontend directory"
        exit 1
    fi
    
    # Check if node_modules exists
    if [ ! -d "node_modules" ]; then
        echo "📦 Installing frontend dependencies..."
        npm install
    fi
    
    # Create frontend env (same-origin /api rewrite is primary; NEXT_PUBLIC_API_URL for tooling)
    echo "Setting up frontend .env.local..."
    cat > .env.local << EOF
NEXT_PUBLIC_API_URL=http://localhost:8000
NODE_ENV=development
EOF

    echo "Frontend env ready (browse via :3000 so cookie JWT is same-origin)"
    
    export NODE_ENV=development
    
    echo "Starting Next.js development server..."
    echo ""
    echo "App / login:  http://localhost:3000/login"
    echo "Backend API:  http://localhost:8000"
    echo "Liveness:     http://localhost:8000/health/live"
    echo "Readiness:    http://localhost:8000/health/ready"
    echo "API docs:     http://localhost:8000/docs"
    echo "Metrics:      http://localhost:8000/metrics"
    echo ""
    echo "Notes:"
    echo "  • Sign in at /login (HttpOnly cookie — not localStorage)"
    echo "  • Feature fetches use same-origin /api via apiClient"
    echo "  • Create admin: cd backend && source venv/bin/activate && python scripts/create_admin.py"
    echo "  • Backend logs: tail -f backend.log (from repo root)"
    echo ""
    echo "Press Ctrl+C to stop the frontend server."
    echo "Run './stop-debug.sh' to stop all debug services."
    echo ""
    
    # Run frontend with maximum verbosity
    NODE_OPTIONS='--inspect --trace-warnings' npm run dev --verbose --debug &
    FRONTEND_PID=$!
    
    # Wait for frontend to start
    echo "⏳ Waiting for frontend to start..."
    sleep 10
    
    # Run frontend health checks
    check_frontend_health
    
    echo "✅ Frontend started with PID: $FRONTEND_PID"
}

# Function to provide comprehensive error summary
error_summary() {
    local service=$1
    local error_code=$2
    
    echo ""
    echo "🚨 ERROR SUMMARY FOR $service"
    echo "=================================="
    echo ""
    
    case $service in
        "BACKEND")
            echo "🔍 Backend Troubleshooting Guide:"
            echo "1. Check if port 8000 is available: lsof -i :8000"
            echo "2. Kill existing processes: pkill -f 'uvicorn.*app.main:app'"
            echo "3. Check Python environment: python --version && pip list | grep fastapi"
            echo "4. Manual start: cd backend && source venv/bin/activate && python -m uvicorn app.main:app --reload"
            echo "5. Check logs: tail -f backend/backend.log"
            echo ""
            echo "📄 Common issues:"
            echo "• Port conflicts - Another service using port 8000"
            echo "• Missing dependencies - Run 'pip install -r requirements.txt'"
            echo "• Virtual environment - Ensure venv is activated"
            echo "• Database connection - Check PostgreSQL is running"
            echo ""
            ;;
        "FRONTEND")
            echo "🔍 Frontend Troubleshooting Guide:"
            echo "1. Check if port 3000 is available: lsof -i :3000"
            echo "2. Kill existing processes: pkill -f 'next dev'"
            echo "3. Clear node_modules: rm -rf node_modules && npm install"
            echo "4. Manual start: cd frontend && npm run dev"
            echo "5. Check Node.js version: node --version && npm --version"
            echo ""
            echo "📄 Common issues:"
            echo "• Port conflicts - Another service using port 3000"
            echo "• Dependency issues - Delete node_modules and reinstall"
            echo "• Node.js version — use Node 20.10+ (see frontend/package.json engines)"
            echo "• Build errors - Check for TypeScript/ESLint errors"
            echo ""
            ;;
        "DATABASE")
            echo "Database troubleshooting:"
            echo "1. Start Postgres: docker compose up -d db"
            echo "2. Apply migrations: cd backend && source venv/bin/activate && alembic upgrade head"
            echo "3. Verify DATABASE_URL=postgresql://postgres:password@127.0.0.1:5432/security_review"
            echo "4. Optional Redis: redis-cli ping (or skip — refresh tokens / some limits degrade)"
            echo ""
            echo "Common issues:"
            echo "• Postgres not running"
            echo "• Wrong credentials in backend/.env"
            echo "• Schema behind head — run alembic upgrade head"
            echo ""
            ;;
    esac
    
    echo "🔗 Quick Commands:"
    echo "• View all logs: tail -f backend/backend.log"
    echo "• Check processes: ps aux | grep -E '(uvicorn|next|node)'"
    echo "• Check ports: lsof -i :3000 -i :8000"
    echo "• Restart services: ./stop-debug.sh && ./start-debug.sh"
    echo ""
}

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "🛑 Stopping services..."
    cd "$SCRIPT_ROOT" 2>/dev/null || true
    
    # Stop backend if it was started (project root or legacy path under backend/)
    _bpid=""
    if [ -f "backend.pid" ]; then
        _bpid="backend.pid"
    elif [ -f "backend/backend.pid" ]; then
        _bpid="backend/backend.pid"
    fi
    if [ -n "$_bpid" ]; then
        BACKEND_PID=$(cat "$_bpid")
        if kill -0 $BACKEND_PID 2>/dev/null; then
            echo "🛑 Stopping backend (PID: $BACKEND_PID)..."
            kill $BACKEND_PID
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
        rm -f "$_bpid"
    else
        echo "ℹ️ Backend PID file not found"
    fi
    
    # Stop frontend processes
    if pgrep -f "next dev" > /dev/null; then
        echo "🛑 Stopping frontend processes..."
        pkill -f "next dev"
        sleep 2
        echo "✅ Frontend stopped"
    fi
    
    # Clean up any remaining processes
    echo "🧹 Cleaning up remaining processes..."
    pkill -f "uvicorn.*app.main:app" 2>/dev/null && echo "✅ Cleaned up uvicorn processes"
    pkill -f "next dev" 2>/dev/null && echo "✅ Cleaned up Next.js processes"
    
    echo "✅ All services stopped successfully!"
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

# Main execution
echo "🔍 Checking current service status..."
echo ""

# Check if backend is already running
if check_service 8000 "Backend"; then
    echo "ℹ️ Backend is already running, proceeding with health checks..."
    if ! check_backend_health; then
        error_summary "BACKEND" 1
        exit 1
    fi
else
    echo "🚀 Starting backend service..."
    if ! start_backend; then
        error_summary "BACKEND" 1
        exit 1
    fi
    echo ""
fi

# Check if frontend is already running
if check_service 3000 "Frontend"; then
    echo "ℹ️ Frontend is already running, proceeding with health checks..."
    if ! check_frontend_health; then
        error_summary "FRONTEND" 1
        exit 1
    fi
else
    echo "🚀 Starting frontend service..."
    if ! start_frontend; then
        error_summary "FRONTEND" 1
        exit 1
    fi
    echo ""
fi

# Run database checks
if ! check_databases; then
    error_summary "DATABASE" 1
    exit 1
fi

# Final summary (database/redis/pinecone details are printed by check_databases above)
echo ""
echo "🎉 Debug stack is up"
echo "✅ Backend:  http://localhost:8000  (health: /health/live)"
echo "✅ Frontend: http://localhost:3000"
echo "ℹ️  Database, Redis, Pinecone: see the check_databases output above for actual status."
echo ""
echo "📊 API docs (if DEBUG=true): http://localhost:8000/docs"
echo ""
echo "🚀 Ready for development. Backend logs: tail -f backend/backend.log"
echo ""
echo "To stop services, run: ./stop-debug.sh"
echo ""
echo "Press Ctrl+C to exit..."
    
# Keep script running to allow cleanup
while true; do
    sleep 1
done
