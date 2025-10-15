#!/bin/bash

# Agentic Graph RAG - Quick Start Script

set -e

echo "🚀 Starting Agentic Graph RAG System..."
echo "=================================="

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

# Check if docker-compose is available
if ! command -v docker-compose &> /dev/null; then
    echo "❌ docker-compose not found. Please install docker-compose."
    exit 1
fi

# Check if .env file exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env file with your API keys before continuing."
    echo "   Required: OPENAI_API_KEY, PINECONE_API_KEY"
    read -p "Press Enter when you've updated the .env file..."
fi

# Create necessary directories
echo "📁 Creating necessary directories..."
mkdir -p backend/uploads
mkdir -p data/neo4j
mkdir -p data/postgres
mkdir -p data/redis
mkdir -p logs

# Pull latest images
echo "📥 Pulling Docker images..."
docker-compose pull

# Start the services
echo "🐳 Starting services with Docker Compose..."
docker-compose up -d

# Wait for services to be ready
echo "⏳ Waiting for services to start..."
sleep 30

# Check service health
echo "🔍 Checking service health..."
services=(
    "http://localhost:8000/health"
    "http://localhost:3000/api/health"
)

for service in "${services[@]}"; do
    if curl -f -s "$service" > /dev/null; then
        echo "✅ Service at $service is healthy"
    else
        echo "❌ Service at $service is not responding"
    fi
done

# Display status
echo ""
echo "🎉 Agentic Graph RAG is now running!"
echo "=================================="
echo "Frontend:     http://localhost:3000"
echo "Backend API:  http://localhost:8000"
echo "API Docs:     http://localhost:8000/docs"
echo "Neo4j Browser: http://localhost:7474"
echo "Grafana:      http://localhost:3001 (admin/admin)"
echo ""
echo "📊 To view logs: docker-compose logs -f"
echo "🛑 To stop: docker-compose down"
echo ""
echo "📖 Check README.md for detailed usage instructions."