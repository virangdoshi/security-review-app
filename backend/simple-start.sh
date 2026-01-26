#!/bin/bash

echo "🚀 Simple Backend Service Launcher"
echo ""

# Check if we're in the project root
if [ ! -f "simple-start.sh" ]; then
    echo "📁 Changing to project root directory..."
    cd "$(dirname "$0")"
fi

# Function to start backend service
start_backend() {
    echo "🚀 Starting Backend Service..."
    
    # Check if backend directory exists
    if [ ! -d "backend" ]; then
        echo "❌ Backend directory not found"
        echo "📁 Creating backend directory..."
        mkdir -p backend
        echo "📝 Creating basic backend structure..."
        cd backend
        
        # Create basic files
        cat > main.py << 'EOF'
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Security Design Review Assistant API")

# Enhanced CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001", 
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "accept",
        "accept-language",
        "content-language",
        "content-type",
        "authorization",
        "x-requested-with",
        "x-forwarded-for",
        "x-forwarded-host",
        "x-forwarded-proto",
        "origin",
        "user-agent",
        "referer",
        "sec-fetch-dest",
        "sec-fetch-mode",
        "sec-fetch-site",
        "sec-ch-ua",
        "sec-ch-ua-mobile",
        "sec-ch-ua-platform"
    ],
    expose_headers=[
        "content-length",
        "content-encoding",
        "content-type",
        "x-request-id",
        "x-response-time"
    ]
)

@app.get("/")
async def root():
    return {"message": "Backend service is running"}

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "backend"}

@app.options("/api/integrations/{integration_name}/connect")
async def connect_integration_options(integration_name: str):
    """Handle preflight requests for integration connection"""
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=200,
        content={"message": "CORS preflight request successful"}
    )

@app.post("/api/integrations/{integration_name}/connect")
async def connect_integration(integration_name: str):
    """Connect to a knowledge base integration"""
    return {"message": f"Successfully connected to {integration_name}"}

if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting FastAPI server...")
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True, log_level="debug")
EOF
        cd ..
    fi
fi
}

# Main execution
echo "🔍 Checking current service status..."
echo ""

# Check if backend is already running
if lsof -i :8000 > /dev/null 2>&1; then
    echo "ℹ️ Backend is already running on port 8000"
    
    # Test backend health
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ Backend health check passed"
        echo "🌐 Backend API: http://localhost:8000"
        echo "📊 API Documentation: http://localhost:8000/docs"
        echo "💚 Health Check: http://localhost:8000/health"
    else
        echo "⚠️ Backend health check failed"
    fi
else
    echo "🚀 Starting backend service..."
    start_backend
fi

echo ""
echo "📊 Backend Service Status:"
echo "Backend API: http://localhost:8000"
echo "API Documentation: http://localhost:8000/docs"
echo "Health Check: http://localhost:8000/health"
echo ""
echo "🔍 To check backend health:"
echo "curl http://localhost:8000/health"
echo ""
echo "🛑 To stop backend service:"
echo "pkill -f 'uvicorn main:app'"
echo ""
echo "🚀 To restart backend service:"
echo "./simple-start.sh"
