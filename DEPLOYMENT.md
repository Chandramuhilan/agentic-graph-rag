# Deployment Guide

**Complete Setup and Configuration Guide**

This guide walks you through deploying the Agentic Graph RAG system, from initial setup to production deployment.

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Prerequisites](#prerequisites)
3. [Configuration](#configuration)
4. [Running the System](#running-the-system)
5. [Service Architecture](#service-architecture)
6. [Troubleshooting](#troubleshooting)
7. [Production Deployment](#production-deployment)
8. [Monitoring](#monitoring)

---

Get the system running in 5 minutes:

### Step 1: Install Docker

Download and install [Docker Desktop](https://www.docker.com/products/docker-desktop/)

### Step 2: Get API Keys

1. **OpenAI API Key**: [Get from OpenAI](https://platform.openai.com/api-keys)
2. **Pinecone API Key**: [Get from Pinecone](https://app.pinecone.io/)

### Step 3: Clone and Configure

```powershell
# Clone repository
git clone <your-repo-url>
cd agentic-graph-rag

# Create environment file
Copy-Item backend\.env.example backend\.env

# Edit backend\.env with your API keys
notepad backend\.env
```

### Step 4: Start Services

```powershell
# Start all services
docker-compose up -d

# Wait for services to be ready (~30 seconds)
# Check status
docker-compose ps
```

### Step 5: Access the System

- **Frontend**: http://localhost:3000
- **API Documentation**: http://localhost:8000/docs
- **Neo4j Browser**: http://localhost:7474 (neo4j/password)
- **Grafana Monitoring**: http://localhost:3001 (admin/admin)

**✅ System is now running!**

---

## Prerequisites

### Required Software

| Software       | Version | Purpose               | Download                        |
| -------------- | ------- | --------------------- | ------------------------------- |
| Docker Desktop | 4.0+    | Container runtime     | [docker.com](https://docker.com)   |
| Docker Compose | 2.0+    | Service orchestration | Included with Docker Desktop    |
| Git            | Latest  | Version control       | [git-scm.com](https://git-scm.com) |

### Required API Keys

| Service  | Purpose                        | Get Key From                                             |
| -------- | ------------------------------ | -------------------------------------------------------- |
| OpenAI   | LLM for agents and extraction  | [platform.openai.com](https://platform.openai.com/api-keys) |
| Pinecone | Vector database for embeddings | [app.pinecone.io](https://app.pinecone.io/)                 |

### System Requirements

| Resource | Minimum                     | Recommended             |
| -------- | --------------------------- | ----------------------- |
| RAM      | 8 GB                        | 16 GB                   |
| CPU      | 2 cores                     | 4+ cores                |
| Disk     | 10 GB                       | 20 GB                   |
| OS       | Windows 10/11, macOS, Linux | Any with Docker support |

---

## Configuration

### Environment Variables

The system uses environment files for configuration. Main configuration file: `backend/.env`

#### Required Variables

```env
# OpenAI Configuration
OPENAI_API_KEY=sk-...                    # Your OpenAI API key
OPENAI_MODEL=gpt-4                       # Model to use (gpt-4, gpt-3.5-turbo)

# Pinecone Configuration
PINECONE_API_KEY=...                     # Your Pinecone API key
PINECONE_ENVIRONMENT=us-east-1-aws       # Pinecone environment
PINECONE_INDEX_NAME=agentic-graph-rag    # Index name

# Neo4j Configuration
NEO4J_URI=bolt://neo4j:7687              # Neo4j connection URI
NEO4J_USER=neo4j                         # Neo4j username
NEO4J_PASSWORD=password                  # Neo4j password

# PostgreSQL Configuration
POSTGRES_HOST=postgres                   # PostgreSQL host
POSTGRES_PORT=5432                       # PostgreSQL port
POSTGRES_DB=agentic_rag                  # Database name
POSTGRES_USER=postgres                   # Database user
POSTGRES_PASSWORD=password               # Database password

# Redis Configuration
REDIS_HOST=redis                         # Redis host
REDIS_PORT=6379                          # Redis port
```

#### Optional Variables

```env
# System Configuration
DEBUG=False                              # Enable debug mode
LOG_LEVEL=INFO                           # Logging level (DEBUG, INFO, WARNING, ERROR)

# Performance Tuning
MAX_WORKERS=4                            # Celery worker count
CACHE_TTL=3600                           # Cache time-to-live (seconds)
QUERY_TIMEOUT=30                         # Query timeout (seconds)

# Security
SECRET_KEY=your-secret-key-here          # Application secret key
ALLOWED_ORIGINS=http://localhost:3000    # CORS allowed origins

# AWS Neptune (Optional - if using Neptune)
NEPTUNE_ENDPOINT=...                     # Neptune cluster endpoint
NEPTUNE_PORT=8182                        # Neptune port
GRAPH_DB_TYPE=neo4j                      # neo4j or neptune
```

---

## Running the System

### Using Docker Compose (Recommended)

#### Start All Services

```powershell
# Start in background (detached mode)
docker-compose up -d

# View logs
docker-compose logs -f

# View logs for specific service
docker-compose logs -f backend
```

#### Stop Services

```powershell
# Stop all services
docker-compose down

# Stop and remove volumes (fresh start)
docker-compose down -v
```

#### Restart Services

```powershell
# Restart all services
docker-compose restart

# Restart specific service
docker-compose restart backend
```

#### Check Service Status

```powershell
# View running services
docker-compose ps

# Check service health
docker-compose ps --format json
```

### Manual Development Setup

For development without Docker:

#### Backend Setup

```powershell
cd backend

# Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Start backend server
uvicorn app.main:app --reload --port 8000
```

#### Frontend Setup

```powershell
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

#### Required Services

You'll still need to run these services manually:

- Neo4j: Download from [neo4j.com](https://neo4j.com/download/)
- PostgreSQL: Download from [postgresql.org](https://postgresql.org/download/)
- Redis: Download from [redis.io](https://redis.io/download/)

---

## Service Architecture

The system consists of 8 containerized services:

### Core Services

| Service            | Port       | Purpose        | Technology    |
| ------------------ | ---------- | -------------- | ------------- |
| **frontend** | 3000       | Web UI         | Next.js 14    |
| **backend**  | 8000       | API Server     | FastAPI       |
| **neo4j**    | 7474, 7687 | Graph Database | Neo4j 5.0     |
| **postgres** | 5432       | Metadata Store | PostgreSQL 15 |
| **redis**    | 6379       | Cache & Queue  | Redis 7       |

### Background Services

| Service                 | Port | Purpose            | Technology |
| ----------------------- | ---- | ------------------ | ---------- |
| **celery-worker** | -    | Async Tasks        | Celery     |
| **prometheus**    | 9090 | Metrics Collection | Prometheus |
| **grafana**       | 3001 | Dashboards         | Grafana    |

### Service Dependencies

```
Frontend (3000)
    ↓
Backend (8000)
    ↓
    ├─→ Neo4j (7687) ──────→ Graph Data
    ├─→ PostgreSQL (5432) ─→ Metadata
    ├─→ Redis (6379) ──────→ Cache/Queue
    └─→ Pinecone (API) ────→ Vectors

Celery Workers
    ↓
    ├─→ Redis (Queue)
    └─→ Backend Services

Monitoring
    ├─→ Prometheus (9090) ─→ Metrics
    └─→ Grafana (3001) ────→ Dashboards
```

### Data Flow

1. **Document Upload**:

   - Frontend → Backend API → Celery Queue
   - Celery Worker → Document Processing
   - Results → Neo4j + Pinecone + PostgreSQL
2. **Query Processing**:

   - Frontend → Backend API
   - Backend → Agent System
   - Agents → Neo4j (graph) + Pinecone (vectors)
   - Response → Frontend
3. **Monitoring**:

   - All Services → Prometheus
   - Prometheus → Grafana
   - Grafana → Dashboards

---

## Troubleshooting

### Common Issues

#### Issue 1: Services Won't Start

**Symptom**: `docker-compose up` fails or services crash

**Solutions**:

```powershell
# Check Docker is running
docker ps

# View error logs
docker-compose logs backend

# Clean start (removes old data)
docker-compose down -v
docker-compose up -d
```

#### Issue 2: Cannot Connect to Neo4j

**Symptom**: "Failed to connect to Neo4j" errors

**Solutions**:

```powershell
# Check Neo4j is running
docker-compose ps neo4j

# Check Neo4j logs
docker-compose logs neo4j

# Verify credentials in backend/.env
# Default: neo4j/password

# Test connection manually
docker exec -it neo4j cypher-shell -u neo4j -p password
```

#### Issue 3: Frontend Can't Reach Backend

**Symptom**: API calls fail with CORS or connection errors

**Solutions**:

```powershell
# Check backend is running
docker-compose ps backend

# Check backend logs
docker-compose logs backend

# Verify NEXT_PUBLIC_API_URL in frontend
# Should be: http://localhost:8000

# Test API directly
curl http://localhost:8000/api/v1/health
```

#### Issue 4: Out of Memory

**Symptom**: Services crash with OOM errors

**Solutions**:

```powershell
# Increase Docker memory limit
# Docker Desktop → Settings → Resources → Memory

# Reduce worker count in backend/.env
MAX_WORKERS=2

# Restart services
docker-compose restart
```

#### Issue 5: Pinecone Connection Failed

**Symptom**: "Failed to connect to Pinecone" errors

**Solutions**:

- Verify API key in `backend/.env`
- Check Pinecone environment name
- Ensure index exists (create in Pinecone console)
- Check index dimension matches (1536 for OpenAI embeddings)

### Checking Service Health

```powershell
# Check all services
docker-compose ps

# Test backend health
curl http://localhost:8000/api/v1/health

# Test Neo4j connection
docker exec -it neo4j cypher-shell -u neo4j -p password "MATCH (n) RETURN count(n);"

# Check Celery workers
docker-compose logs celery-worker

# View system resources
docker stats
```

### Logs and Debugging

```powershell
# View all logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f backend

# View last 100 lines
docker-compose logs --tail=100 backend

# Search logs for errors
docker-compose logs backend | Select-String "ERROR"

# Enable debug mode
# Edit backend/.env:
DEBUG=True
LOG_LEVEL=DEBUG

# Restart to apply
docker-compose restart backend
```

---

## Production Deployment

### Pre-Deployment Checklist

- [ ] Change all default passwords
- [ ] Set strong `SECRET_KEY`
- [ ] Set `DEBUG=False`
- [ ] Configure proper CORS origins
- [ ] Set up SSL/TLS certificates
- [ ] Configure firewall rules
- [ ] Set up backup strategies
- [ ] Configure monitoring alerts
- [ ] Review and adjust resource limits
- [ ] Set up log aggregation

### Environment Configuration

```env
# Production Settings
DEBUG=False
LOG_LEVEL=INFO
ENVIRONMENT=production

# Security
SECRET_KEY=<strong-random-key-here>
ALLOWED_ORIGINS=https://yourdomain.com

# Passwords (use strong passwords)
NEO4J_PASSWORD=<strong-password>
POSTGRES_PASSWORD=<strong-password>

# Performance
MAX_WORKERS=8
CACHE_TTL=7200
```

### Using Docker Compose (Production)

```powershell
# Build with production settings
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Scale workers
docker-compose up -d --scale celery-worker=4

# Update services (zero downtime)
docker-compose pull
docker-compose up -d --no-deps --build <service-name>
```

### Cloud Deployment (AWS Example)

#### AWS Services Required

- **ECS/EKS**: Container orchestration
- **RDS**: PostgreSQL managed database
- **ElastiCache**: Redis managed cache
- **EFS**: Shared file storage
- **ALB**: Load balancer
- **CloudWatch**: Monitoring

#### AWS Neptune Integration

```env
# Enable Neptune
GRAPH_DB_TYPE=neptune
NEPTUNE_ENDPOINT=<cluster>.neptune.amazonaws.com
NEPTUNE_PORT=8182
```

### SSL/TLS Configuration

```nginx
# Nginx reverse proxy example
server {
    listen 443 ssl;
    server_name yourdomain.com;
  
    ssl_certificate /etc/ssl/certs/cert.pem;
    ssl_certificate_key /etc/ssl/private/key.pem;
  
    location / {
        proxy_pass http://frontend:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
  
    location /api {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### Backup Strategies

#### Neo4j Backup

```powershell
# Backup Neo4j database
docker exec neo4j neo4j-admin database dump neo4j --to=/backups/neo4j-backup.dump

# Restore from backup
docker exec neo4j neo4j-admin database load neo4j --from=/backups/neo4j-backup.dump
```

#### PostgreSQL Backup

```powershell
# Backup PostgreSQL
docker exec postgres pg_dump -U postgres agentic_rag > backup.sql

# Restore from backup
docker exec -i postgres psql -U postgres agentic_rag < backup.sql
```

### Performance Tuning

```env
# Backend Performance
MAX_WORKERS=8                    # CPU cores * 2
WORKER_CONNECTIONS=1000
QUERY_TIMEOUT=60

# Neo4j Performance
NEO4J_MEMORY_HEAP_INITIAL=2G
NEO4J_MEMORY_HEAP_MAX=4G
NEO4J_MEMORY_PAGECACHE=2G

# PostgreSQL Performance
POSTGRES_MAX_CONNECTIONS=200
POSTGRES_SHARED_BUFFERS=2GB
POSTGRES_EFFECTIVE_CACHE_SIZE=6GB

# Redis Performance
REDIS_MAXMEMORY=2GB
REDIS_MAXMEMORY_POLICY=allkeys-lru
```

---

## Monitoring

### Access Monitoring Dashboards

- **Grafana**: http://localhost:3001

  - Username: admin
  - Password: admin (change on first login)
- **Prometheus**: http://localhost:9090

### Key Metrics to Monitor

#### System Health

- CPU usage per service
- Memory usage per service
- Disk I/O
- Network traffic

#### Application Metrics

- API request rate
- API error rate
- Average response time
- Query latency

#### Agent Performance

- Agent decision time
- Strategy selection accuracy
- Retrieval quality scores
- Refinement iterations

#### Database Metrics

- Neo4j query time
- PostgreSQL query time
- Pinecone search latency
- Redis cache hit rate

### Setting Up Alerts

Configure alerts in Grafana:

1. Go to Alerting → Alert rules
2. Create new alert rule
3. Set conditions (e.g., error rate > 5%)
4. Configure notification channels (email, Slack, etc.)

Example alert conditions:

- API error rate > 5%
- Average response time > 2s
- CPU usage > 80%
- Memory usage > 90%
- Disk space < 20% free

### Viewing Logs

```powershell
# Real-time logs
docker-compose logs -f

# Logs from last hour
docker-compose logs --since 1h

# Export logs
docker-compose logs > logs.txt
```

---

## Additional Resources

### Documentation

- **Architecture Details**: See [ARCHITECTURE.md](ARCHITECTURE.md)
- **Project Overview**: See [README.md](README.md)

### Support Resources

- **API Documentation**: http://localhost:8000/docs (when running)
- **Neo4j Documentation**: https://neo4j.com/docs/
- **FastAPI Documentation**: https://fastapi.tiangolo.com/
- **Next.js Documentation**: https://nextjs.org/docs

### Configuration Examples

All configuration examples are available in:

- `backend/.env.example` - Backend environment variables
- `frontend/.env.example` - Frontend environment variables
- `docker-compose.yml` - Service configuration
- `config/` - Additional configuration files

---

## Quick Reference

### Essential Commands

```powershell
# Start system
docker-compose up -d

# Stop system
docker-compose down

# View logs
docker-compose logs -f

# Restart service
docker-compose restart <service-name>

# Check status
docker-compose ps

# Update services
docker-compose pull && docker-compose up -d

# Clean restart
docker-compose down -v && docker-compose up -d
```

### Access Points

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Neo4j Browser: http://localhost:7474
- Grafana: http://localhost:3001
- Prometheus: http://localhost:9090

---

**System Status**: Production-Ready | **Difficulty**: Hard | **Time to Deploy**: 5-10 minutes
