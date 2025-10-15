from fastapi import APIRouter
from app.api.endpoints import ingest, ontology, graph, query, auth, health

api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(health.router, prefix="/health", tags=["health-monitoring"])
api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(ingest.router, prefix="/ingest", tags=["document-ingestion"])
api_router.include_router(ontology.router, prefix="/ontology", tags=["ontology-management"])
api_router.include_router(graph.router, prefix="/graph", tags=["knowledge-graph"])
api_router.include_router(query.router, prefix="/query", tags=["intelligent-retrieval"])