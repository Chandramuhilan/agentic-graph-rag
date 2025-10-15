# Agentic Graph RAG - Quick Start Script (Windows)

$ErrorActionPreference = "Stop"

Write-Host "🚀 Starting Agentic Graph RAG System..." -ForegroundColor Green
Write-Host "==================================" -ForegroundColor Green

# Check if Docker is running
try {
    docker info | Out-Null
} catch {
    Write-Host "❌ Docker is not running. Please start Docker Desktop first." -ForegroundColor Red
    exit 1
}

# Check if docker-compose is available
if (!(Get-Command docker-compose -ErrorAction SilentlyContinue)) {
    Write-Host "❌ docker-compose not found. Please install docker-compose." -ForegroundColor Red
    exit 1
}

# Check if .env file exists
if (!(Test-Path ".env")) {
    Write-Host "📝 Creating .env file from template..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "⚠️  Please edit .env file with your API keys before continuing." -ForegroundColor Yellow
    Write-Host "   Required: OPENAI_API_KEY, PINECONE_API_KEY" -ForegroundColor Yellow
    Read-Host "Press Enter when you've updated the .env file"
}

# Create necessary directories
Write-Host "📁 Creating necessary directories..." -ForegroundColor Yellow
$directories = @(
    "backend\uploads",
    "data\neo4j",
    "data\postgres", 
    "data\redis",
    "logs"
)

foreach ($dir in $directories) {
    if (!(Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}

# Pull latest images
Write-Host "📥 Pulling Docker images..." -ForegroundColor Yellow
docker-compose pull

# Start the services
Write-Host "🐳 Starting services with Docker Compose..." -ForegroundColor Yellow
docker-compose up -d

# Wait for services to be ready
Write-Host "⏳ Waiting for services to start..." -ForegroundColor Yellow
Start-Sleep -Seconds 30

# Check service health
Write-Host "🔍 Checking service health..." -ForegroundColor Yellow
$services = @(
    "http://localhost:8000/health",
    "http://localhost:3000/api/health"
)

foreach ($service in $services) {
    try {
        $response = Invoke-RestMethod -Uri $service -Method Get -TimeoutSec 5
        Write-Host "✅ Service at $service is healthy" -ForegroundColor Green
    } catch {
        Write-Host "❌ Service at $service is not responding" -ForegroundColor Red
    }
}

# Display status
Write-Host ""
Write-Host "🎉 Agentic Graph RAG is now running!" -ForegroundColor Green
Write-Host "==================================" -ForegroundColor Green
Write-Host "Frontend:      http://localhost:3000" -ForegroundColor Cyan
Write-Host "Backend API:   http://localhost:8000" -ForegroundColor Cyan
Write-Host "API Docs:      http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host "Neo4j Browser: http://localhost:7474" -ForegroundColor Cyan
Write-Host "Grafana:       http://localhost:3001 (admin/admin)" -ForegroundColor Cyan
Write-Host ""
Write-Host "📊 To view logs: docker-compose logs -f" -ForegroundColor Yellow
Write-Host "🛑 To stop: docker-compose down" -ForegroundColor Yellow
Write-Host ""
Write-Host "📖 Check README.md for detailed usage instructions." -ForegroundColor Yellow