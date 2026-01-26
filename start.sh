#!/bin/bash

# Security Design Review Assistant - Startup Script

echo "🚀 Starting Security Design Review Assistant..."

# Check if .env file exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env file with your API keys before running!"
    echo ""
    echo "Required environment variables:"
    echo "- OPENAI_API_KEY"
    echo "- ANTHROPIC_API_KEY"
    echo "- PINECONE_API_KEY"
    echo "- PINECONE_ENVIRONMENT"
    echo ""
    echo "Edit .env file and run this script again."
    exit 1
fi

# Start services with Docker Compose
echo "🐳 Starting services with Docker Compose..."
docker-compose up -d

# Wait for services to be ready
echo "⏳ Waiting for services to start..."
sleep 10

# Check if services are running
echo "🔍 Checking service status..."
docker-compose ps

echo ""
echo "✅ Services should be starting up!"
echo ""
echo "🌐 Frontend: http://localhost:3000"
echo "🔧 Backend API: http://localhost:8000"
echo "📖 API Documentation: http://localhost:8000/docs"
echo ""
echo "To view logs: docker-compose logs -f"
echo "To stop: docker-compose down"
