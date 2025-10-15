# Development Setup Script

$ErrorActionPreference = "Stop"

Write-Host "🛠 Setting up Agentic Graph RAG for Development..." -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Green

# Check prerequisites
$prerequisites = @{
    "python" = "Python 3.11+"
    "node" = "Node.js 18+"
    "npm" = "npm"
    "git" = "Git"
}

foreach ($cmd in $prerequisites.Keys) {
    if (!(Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Host "❌ $($prerequisites[$cmd]) is required but not installed." -ForegroundColor Red
        exit 1
    } else {
        Write-Host "✅ $cmd found" -ForegroundColor Green
    }
}

# Setup environment file
if (!(Test-Path ".env")) {
    Write-Host "📝 Creating .env file from template..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "⚠️  Please edit .env file with your API keys." -ForegroundColor Yellow
}

# Backend setup
Write-Host "🐍 Setting up Python backend..." -ForegroundColor Yellow
Set-Location "backend"

# Create virtual environment
if (!(Test-Path "venv")) {
    Write-Host "Creating Python virtual environment..." -ForegroundColor Yellow
    python -m venv venv
}

# Activate virtual environment and install dependencies
Write-Host "Installing Python dependencies..." -ForegroundColor Yellow
& ".\venv\Scripts\Activate.ps1"
pip install --upgrade pip
pip install -r requirements.txt

Set-Location ".."

# Frontend setup
Write-Host "📦 Setting up Node.js frontend..." -ForegroundColor Yellow
Set-Location "frontend"

# Install dependencies
Write-Host "Installing Node.js dependencies..." -ForegroundColor Yellow
npm install

Set-Location ".."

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

Write-Host ""
Write-Host "🎉 Development environment setup complete!" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Start services: docker-compose up -d (for databases)" -ForegroundColor White
Write-Host "2. Backend: cd backend && .\venv\Scripts\Activate.ps1 && uvicorn app.main:app --reload" -ForegroundColor White
Write-Host "3. Frontend: cd frontend && npm run dev" -ForegroundColor White
Write-Host ""
Write-Host "Or use: .\start.ps1 for full Docker setup" -ForegroundColor Yellow