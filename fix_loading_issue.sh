#!/bin/bash

echo "🔧 Fixing 'Loading security reviews...' issue"
echo "============================================"

# Function to check if port is in use
check_port() {
    local port=$1
    if lsof -i :$port > /dev/null 2>&1; then
        echo "✅ Port $port is in use"
        return 0
    else
        echo "❌ Port $port is not in use"
        return 1
    fi
}

# Function to test API endpoint
test_api() {
    local endpoint=$1
    echo "🔍 Testing $endpoint"
    
    if command -v curl > /dev/null; then
        response=$(curl -s -w "\n%{http_code}" "$endpoint" 2>/dev/null)
        http_code=$(echo "$response" | tail -n1)
        body=$(echo "$response" | head -n-1)
        
        echo "Status: $http_code"
        if [ "$http_code" = "200" ]; then
            echo "✅ API endpoint working"
            echo "Response: ${body:0:100}..."
            return 0
        else
            echo "❌ API endpoint failed"
            echo "Response: $body"
            return 1
        fi
    else
        echo "❌ curl not available"
        return 1
    fi
}

echo ""
echo "1. Checking service status..."

# Check if backend is running
if check_port 8000; then
    echo "✅ Backend is running on port 8000"
else
    echo "❌ Backend is not running on port 8000"
    echo "Starting backend..."
    cd /home/virang/Documents/Github/new-proj/backend
    python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
    sleep 5
fi

# Check if database is accessible
echo ""
echo "2. Testing database connection..."
cd /home/virang/Documents/Github/new-proj/backend
python test_db_connection.py

# Test API endpoints
echo ""
echo "3. Testing API endpoints..."

test_api "http://localhost:8000/health"
test_api "http://localhost:8000/api/analysis/analyses?skip=0&limit=5"

echo ""
echo "4. Checking frontend configuration..."

# Check frontend environment
cd /home/virang/Documents/Github/new-proj/frontend
if [ -f ".env.local" ]; then
    echo "✅ Frontend .env.local exists"
    echo "API URL: $(grep NEXT_PUBLIC_API_URL .env.local)"
else
    echo "❌ Frontend .env.local missing"
    echo "Creating .env.local..."
    cat > .env.local << EOF
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_DEBUG_MODE=true
NEXT_PUBLIC_ENABLE_INTEGRATIONS=true
NODE_ENV=development
LOG_LEVEL=debug
EOF
fi

echo ""
echo "5. Recommendations based on findings..."
echo "======================================="

# Test final API call
if test_api "http://localhost:8000/api/analysis/analyses?skip=0&limit=5"; then
    echo "✅ Issue appears to be fixed!"
    echo ""
    echo "Next steps:"
    echo "1. Start the frontend: cd frontend && npm run dev"
    echo "2. Open http://localhost:3000 in your browser"
    echo "3. Navigate to the security reviews page"
else
    echo "❌ API endpoint still not working"
    echo ""
    echo "Common solutions:"
    echo "1. Start the database: docker-compose up -d db redis"
    echo "2. Restart the backend service"
    echo "3. Check database connection string in .env"
    echo "4. Verify database tables exist"
    echo ""
    echo "Manual database setup (if needed):"
    echo "cd backend && python -c 'from app.database import init_db; import asyncio; asyncio.run(init_db())'"
fi

echo ""
echo "🔧 Fix script completed"
