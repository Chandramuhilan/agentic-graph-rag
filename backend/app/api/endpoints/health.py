"""
Health Check and Monitoring Endpoints
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse

from app.services.database import get_postgres_session, get_neo4j_session, get_redis_client
from app.services.knowledge_graph import KnowledgeGraphService
from app.services.vector_search import VectorSearchService
from app.utils.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)

@router.get("/health")
async def health_check():
    """Basic health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "agentic-graph-rag-api",
        "version": "1.0.0"
    }

@router.get("/health/detailed")
async def detailed_health_check():
    """Comprehensive health check for all services"""
    
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {},
        "overall": True
    }
    
    # Check PostgreSQL
    try:
        async with get_postgres_session() as session:
            await session.execute("SELECT 1")
        health_status["services"]["postgresql"] = {
            "status": "healthy",
            "response_time_ms": 0
        }
    except Exception as e:
        logger.error(f"PostgreSQL health check failed: {e}")
        health_status["services"]["postgresql"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["overall"] = False
    
    # Check Neo4j
    try:
        start_time = datetime.utcnow()
        async with get_neo4j_session() as session:
            result = await session.run("RETURN 1 as test")
            await result.single()
        response_time = (datetime.utcnow() - start_time).total_seconds() * 1000
        
        health_status["services"]["neo4j"] = {
            "status": "healthy",
            "response_time_ms": int(response_time)
        }
    except Exception as e:
        logger.error(f"Neo4j health check failed: {e}")
        health_status["services"]["neo4j"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["overall"] = False
    
    # Check Redis
    try:
        start_time = datetime.utcnow()
        redis_client = await get_redis_client()
        await redis_client.ping()
        response_time = (datetime.utcnow() - start_time).total_seconds() * 1000
        
        health_status["services"]["redis"] = {
            "status": "healthy",
            "response_time_ms": int(response_time)
        }
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        health_status["services"]["redis"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["overall"] = False
    
    # Check Vector Search Service
    try:
        vector_service = VectorSearchService()
        if not vector_service._initialized:
            await vector_service.initialize()
        
        # Simple test search
        start_time = datetime.utcnow()
        await vector_service.search("test", {}, top_k=1)
        response_time = (datetime.utcnow() - start_time).total_seconds() * 1000
        
        health_status["services"]["vector_search"] = {
            "status": "healthy",
            "response_time_ms": int(response_time)
        }
    except Exception as e:
        logger.error(f"Vector search health check failed: {e}")
        health_status["services"]["vector_search"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["overall"] = False
    
    # Set overall status
    health_status["status"] = "healthy" if health_status["overall"] else "unhealthy"
    
    # Return appropriate HTTP status
    status_code = 200 if health_status["overall"] else 503
    return JSONResponse(content=health_status, status_code=status_code)

@router.get("/health/readiness")
async def readiness_check():
    """Kubernetes readiness probe endpoint"""
    
    try:
        # Check if all critical services are available
        async with get_postgres_session() as session:
            await session.execute("SELECT 1")
        
        async with get_neo4j_session() as session:
            result = await session.run("RETURN 1")
            await result.single()
        
        redis_client = await get_redis_client()
        await redis_client.ping()
        
        return {
            "status": "ready",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        return JSONResponse(
            content={
                "status": "not_ready",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            },
            status_code=503
        )

@router.get("/health/liveness")
async def liveness_check():
    """Kubernetes liveness probe endpoint"""
    
    return {
        "status": "alive",
        "timestamp": datetime.utcnow().isoformat(),
        "uptime_seconds": 0  # Would need to track actual uptime
    }

@router.get("/metrics")
async def get_metrics():
    """Get application metrics for monitoring"""
    
    try:
        metrics = {
            "timestamp": datetime.utcnow().isoformat(),
            "system": {
                "name": "agentic-graph-rag",
                "version": "1.0.0",
                "environment": getattr(settings, 'ENVIRONMENT', 'development')
            },
            "database": {},
            "api": {},
            "resources": {}
        }
        
        # Get database metrics
        try:
            async with get_postgres_session() as session:
                # Get document count
                result = await session.execute("SELECT COUNT(*) FROM documents")
                doc_count = result.scalar() or 0
                
                # Get query count
                result = await session.execute("SELECT COUNT(*) FROM query_logs")
                query_count = result.scalar() or 0
                
                metrics["database"]["documents"] = doc_count
                metrics["database"]["queries"] = query_count
                
        except Exception as e:
            logger.error(f"Error getting database metrics: {e}")
            metrics["database"]["error"] = str(e)
        
        # Get graph metrics
        try:
            kg_service = KnowledgeGraphService()
            graph_stats = await kg_service.get_graph_statistics("system")
            metrics["database"]["graph"] = graph_stats
            
        except Exception as e:
            logger.error(f"Error getting graph metrics: {e}")
            metrics["database"]["graph_error"] = str(e)
        
        # Get vector index metrics
        try:
            vector_service = VectorSearchService()
            if not vector_service._initialized:
                await vector_service.initialize()
            
            index_stats = await vector_service.get_index_stats("system")
            metrics["database"]["vector_index"] = index_stats
            
        except Exception as e:
            logger.error(f"Error getting vector metrics: {e}")
            metrics["database"]["vector_error"] = str(e)
        
        return metrics
        
    except Exception as e:
        logger.error(f"Error generating metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating metrics: {str(e)}")

@router.get("/metrics/prometheus")
async def get_prometheus_metrics():
    """Get metrics in Prometheus format"""
    
    try:
        # Get basic metrics
        metrics_data = await get_metrics()
        
        # Convert to Prometheus format
        prometheus_metrics = []
        
        # Add document count
        doc_count = metrics_data.get("database", {}).get("documents", 0)
        prometheus_metrics.append(f"agentic_rag_documents_total {doc_count}")
        
        # Add query count
        query_count = metrics_data.get("database", {}).get("queries", 0)
        prometheus_metrics.append(f"agentic_rag_queries_total {query_count}")
        
        # Add graph metrics
        graph_metrics = metrics_data.get("database", {}).get("graph", {})
        if isinstance(graph_metrics, dict):
            total_nodes = graph_metrics.get("total_nodes", 0)
            total_relations = graph_metrics.get("total_relationships", 0)
            prometheus_metrics.append(f"agentic_rag_graph_nodes_total {total_nodes}")
            prometheus_metrics.append(f"agentic_rag_graph_relationships_total {total_relations}")
        
        # Add vector index metrics
        vector_metrics = metrics_data.get("database", {}).get("vector_index", {})
        if isinstance(vector_metrics, dict):
            total_vectors = vector_metrics.get("total_vectors", 0)
            prometheus_metrics.append(f"agentic_rag_vectors_total {total_vectors}")
        
        # Add timestamp
        import time
        timestamp = int(time.time() * 1000)
        
        # Format as Prometheus exposition format
        output = "\n".join(prometheus_metrics)
        output += f"\n# Timestamp: {timestamp}\n"
        
        return output
        
    except Exception as e:
        logger.error(f"Error generating Prometheus metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating Prometheus metrics: {str(e)}")

@router.get("/status")
async def get_service_status():
    """Get comprehensive service status"""
    
    try:
        status = {
            "service": "agentic-graph-rag",
            "version": "1.0.0",
            "status": "operational",
            "timestamp": datetime.utcnow().isoformat(),
            "components": {},
            "configuration": {
                "openai_configured": bool(settings.OPENAI_API_KEY),
                "pinecone_configured": bool(settings.PINECONE_API_KEY),
                "neo4j_configured": bool(settings.NEO4J_URI),
                "postgres_configured": bool(settings.DATABASE_URL),
                "redis_configured": bool(settings.REDIS_URL)
            }
        }
        
        # Check each component
        components = [
            ("postgresql", get_postgres_session),
            ("neo4j", get_neo4j_session),
            ("redis", get_redis_client)
        ]
        
        for component_name, check_func in components:
            try:
                if component_name == "postgresql":
                    async with check_func() as session:
                        await session.execute("SELECT 1")
                elif component_name == "neo4j":
                    async with check_func() as session:
                        result = await session.run("RETURN 1")
                        await result.single()
                elif component_name == "redis":
                    client = await check_func()
                    await client.ping()
                
                status["components"][component_name] = {
                    "status": "operational",
                    "last_check": datetime.utcnow().isoformat()
                }
            except Exception as e:
                status["components"][component_name] = {
                    "status": "degraded",
                    "error": str(e),
                    "last_check": datetime.utcnow().isoformat()
                }
                status["status"] = "degraded"
        
        return status
        
    except Exception as e:
        logger.error(f"Error getting service status: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting service status: {str(e)}")

@router.post("/health/test")
async def test_service_integration():
    """Test end-to-end service integration"""
    
    try:
        test_results = {
            "timestamp": datetime.utcnow().isoformat(),
            "tests": {},
            "overall_status": "passed"
        }
        
        # Test database connectivity
        try:
            async with get_postgres_session() as session:
                await session.execute("SELECT version()")
            test_results["tests"]["postgres_connection"] = "passed"
        except Exception as e:
            test_results["tests"]["postgres_connection"] = f"failed: {str(e)}"
            test_results["overall_status"] = "failed"
        
        # Test Neo4j connectivity
        try:
            async with get_neo4j_session() as session:
                result = await session.run("CALL dbms.components() YIELD name, versions, edition")
                records = [record async for record in result]
            test_results["tests"]["neo4j_connection"] = "passed"
        except Exception as e:
            test_results["tests"]["neo4j_connection"] = f"failed: {str(e)}"
            test_results["overall_status"] = "failed"
        
        # Test Redis connectivity
        try:
            redis_client = await get_redis_client()
            await redis_client.set("health_test", "ok", ex=60)
            value = await redis_client.get("health_test")
            if value == "ok":
                test_results["tests"]["redis_connection"] = "passed"
            else:
                test_results["tests"]["redis_connection"] = "failed: value mismatch"
                test_results["overall_status"] = "failed"
        except Exception as e:
            test_results["tests"]["redis_connection"] = f"failed: {str(e)}"
            test_results["overall_status"] = "failed"
        
        # Test vector service
        try:
            vector_service = VectorSearchService()
            if not vector_service._initialized:
                await vector_service.initialize()
            test_results["tests"]["vector_service"] = "passed"
        except Exception as e:
            test_results["tests"]["vector_service"] = f"failed: {str(e)}"
            test_results["overall_status"] = "failed"
        
        return test_results
        
    except Exception as e:
        logger.error(f"Error running integration tests: {e}")
        raise HTTPException(status_code=500, detail=f"Error running integration tests: {str(e)}")