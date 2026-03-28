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
    
    # Check if backend directory exists
    if [ ! -d "backend" ]; then
        echo "❌ Backend directory not found"
        echo "📁 Creating backend directory..."
        mkdir backend
        echo "📝 Creating backend structure..."
        cd backend
        
        # Create basic structure
        mkdir -p app/{routers,services,models,database}
        mkdir -p uploads
        
        # Create basic files
        cat > main.py << 'EOF'
from fastapi import FastAPI

app = FastAPI(title="Security Design Review Assistant API")

@app.get("/")
async def root():
    return {"message": "Backend service is running"}

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "backend"}
EOF
        
        cat > requirements.txt << 'EOF'
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-dotenv==1.0.0
EOF
        
        cd ..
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
    
    # Create backend environment file if it doesn't exist
    if [ ! -f "backend/.env" ]; then
        echo "📝 Creating backend .env file..."
        cd backend
        cat > .env << EOF
# Database
DATABASE_URL=mysql+pymysql://user:QJ5%2AzBV%2Cy%7DX%5EP0x%40@127.0.0.1:3306/security_review
REDIS_URL=redis://localhost:6379

# Debug Mode Configuration
DEBUG=true
LOG_LEVEL=debug

# LLM Providers
OPENAI_API_KEY=your_openai_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
DEFAULT_LLM_PROVIDER=openai

# Vector Database
PINECONE_API_KEY=your_pinecone_api_key_here
PINECONE_ENVIRONMENT=your_pinecone_environment

# External Integrations
CONFLUENCE_BASE_URL=https://your-company.atlassian.net
CONFLUENCE_USERNAME=your_email@company.com
CONFLUENCE_API_TOKEN=your_confluence_api_token

NOTION_API_KEY=your_notion_integration_key

SHAREPOINT_CLIENT_ID=your_sharepoint_client_id
SHAREPOINT_CLIENT_SECRET=your_sharepoint_client_secret
SHAREPOINT_TENANT_ID=your_tenant_id
SHAREPOINT_SITE_URL=https://your-company.sharepoint.com

# Security
SECRET_KEY=your_secret_key_here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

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
    
    # Start backend with debug logging
    nohup python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload --log-level debug > ../backend.log 2>&1 &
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
    echo "� Starting backend service..."
    start_backend
else
    echo "🚀 Starting backend service..."
    start_backend
fi

echo ""
echo "📊 Backend Service Status:"
echo "Backend API: http://localhost:8000"
echo "API Documentation: http://localhost:8000/docs"
echo "Health Check: http://localhost:8000/health"
echo "Backend Logs: tail -f backend.log"
echo ""
echo "🔍 To check backend health:"
echo "curl http://localhost:8000/health"
echo ""
echo "🔍 To view backend logs:"
echo "tail -f backend.log"
echo ""
echo "🛑 To stop backend service:"
echo "./stop-debug.sh"
