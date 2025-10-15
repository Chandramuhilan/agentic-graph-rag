from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
from typing import List, Optional, Dict, Any
import logging

from app.services.auth import get_current_user
from app.services.knowledge_graph import KnowledgeGraphService

router = APIRouter()
logger = logging.getLogger(__name__)

@router.get("/statistics")
async def get_graph_statistics(
    ontology_id: Optional[str] = None,
    document_ids: Optional[List[str]] = None,
    current_user: dict = Depends(get_current_user)
):
    """Get knowledge graph statistics"""
    try:
        kg_service = KnowledgeGraphService()
        
        stats = await kg_service.get_graph_statistics(
            user_id=current_user["id"],
            ontology_id=ontology_id,
            document_ids=document_ids
        )
        
        return stats
        
    except Exception as e:
        logger.error(f"Error getting graph statistics: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting graph statistics: {str(e)}")

@router.get("/entities")
async def list_entities(
    skip: int = 0,
    limit: int = 100,
    entity_type: Optional[str] = None,
    ontology_id: Optional[str] = None,
    document_ids: Optional[List[str]] = None,
    current_user: dict = Depends(get_current_user)
):
    """List entities in the knowledge graph"""
    try:
        kg_service = KnowledgeGraphService()
        
        entities = await kg_service.list_entities(
            user_id=current_user["id"],
            skip=skip,
            limit=limit,
            entity_type=entity_type,
            ontology_id=ontology_id,
            document_ids=document_ids
        )
        
        return {"entities": entities}
        
    except Exception as e:
        logger.error(f"Error listing entities: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error listing entities: {str(e)}")

@router.get("/entities/{entity_id}")
async def get_entity_details(
    entity_id: str,
    include_relations: bool = True,
    current_user: dict = Depends(get_current_user)
):
    """Get detailed information about a specific entity"""
    try:
        kg_service = KnowledgeGraphService()
        
        entity = await kg_service.get_entity_details(
            entity_id=entity_id,
            user_id=current_user["id"],
            include_relations=include_relations
        )
        
        if not entity:
            raise HTTPException(status_code=404, detail="Entity not found")
        
        return entity
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting entity details: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting entity details: {str(e)}")

@router.get("/relations")
async def list_relations(
    skip: int = 0,
    limit: int = 100,
    relation_type: Optional[str] = None,
    source_entity_id: Optional[str] = None,
    target_entity_id: Optional[str] = None,
    ontology_id: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """List relations in the knowledge graph"""
    try:
        kg_service = KnowledgeGraphService()
        
        relations = await kg_service.list_relations(
            user_id=current_user["id"],
            skip=skip,
            limit=limit,
            relation_type=relation_type,
            source_entity_id=source_entity_id,
            target_entity_id=target_entity_id,
            ontology_id=ontology_id
        )
        
        return {"relations": relations}
        
    except Exception as e:
        logger.error(f"Error listing relations: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error listing relations: {str(e)}")

@router.post("/query/cypher")
async def execute_cypher_query(
    cypher_query: str,
    parameters: Optional[Dict[str, Any]] = None,
    current_user: dict = Depends(get_current_user)
):
    """Execute a Cypher query against the knowledge graph"""
    try:
        kg_service = KnowledgeGraphService()
        
        # Security: Only allow read queries for now
        if not cypher_query.strip().upper().startswith(('MATCH', 'RETURN', 'WITH', 'OPTIONAL')):
            raise HTTPException(status_code=400, detail="Only read queries are allowed")
        
        # Add user filtering to query
        filtered_query = kg_service.add_user_filter_to_query(cypher_query, current_user["id"])
        
        results = await kg_service.execute_cypher_query(
            query=filtered_query,
            parameters=parameters or {}
        )
        
        return {"results": results}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error executing Cypher query: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error executing query: {str(e)}")

@router.get("/neighbors/{entity_id}")
async def get_entity_neighbors(
    entity_id: str,
    max_depth: int = 2,
    relation_types: Optional[List[str]] = None,
    current_user: dict = Depends(get_current_user)
):
    """Get neighboring entities and relations for a specific entity"""
    try:
        if max_depth > 5:
            raise HTTPException(status_code=400, detail="Maximum depth is 5")
        
        kg_service = KnowledgeGraphService()
        
        neighbors = await kg_service.get_entity_neighbors(
            entity_id=entity_id,
            user_id=current_user["id"],
            max_depth=max_depth,
            relation_types=relation_types
        )
        
        return neighbors
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting entity neighbors: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting neighbors: {str(e)}")

@router.get("/path")
async def find_shortest_path(
    source_entity_id: str,
    target_entity_id: str,
    max_depth: int = 10,
    relation_types: Optional[List[str]] = None,
    current_user: dict = Depends(get_current_user)
):
    """Find shortest path between two entities"""
    try:
        if max_depth > 10:
            raise HTTPException(status_code=400, detail="Maximum depth is 10")
        
        kg_service = KnowledgeGraphService()
        
        path = await kg_service.find_shortest_path(
            source_entity_id=source_entity_id,
            target_entity_id=target_entity_id,
            user_id=current_user["id"],
            max_depth=max_depth,
            relation_types=relation_types
        )
        
        return {"path": path}
        
    except Exception as e:
        logger.error(f"Error finding shortest path: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error finding path: {str(e)}")

@router.get("/subgraph")
async def extract_subgraph(
    entity_ids: List[str],
    include_neighbors: bool = False,
    max_depth: int = 1,
    current_user: dict = Depends(get_current_user)
):
    """Extract a subgraph containing specified entities"""
    try:
        if len(entity_ids) > 100:
            raise HTTPException(status_code=400, detail="Maximum 100 entities allowed")
        
        if max_depth > 3:
            raise HTTPException(status_code=400, detail="Maximum depth is 3")
        
        kg_service = KnowledgeGraphService()
        
        subgraph = await kg_service.extract_subgraph(
            entity_ids=entity_ids,
            user_id=current_user["id"],
            include_neighbors=include_neighbors,
            max_depth=max_depth
        )
        
        return subgraph
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error extracting subgraph: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error extracting subgraph: {str(e)}")

@router.get("/export")
async def export_graph(
    format: str = "json",  # json, graphml, gexf, cypher
    ontology_id: Optional[str] = None,
    document_ids: Optional[List[str]] = None,
    entity_types: Optional[List[str]] = None,
    current_user: dict = Depends(get_current_user)
):
    """Export knowledge graph in various formats"""
    try:
        if format not in ["json", "graphml", "gexf", "cypher"]:
            raise HTTPException(status_code=400, detail="Unsupported export format")
        
        kg_service = KnowledgeGraphService()
        
        exported_data = await kg_service.export_graph(
            user_id=current_user["id"],
            format=format,
            ontology_id=ontology_id,
            document_ids=document_ids,
            entity_types=entity_types
        )
        
        return JSONResponse(content=exported_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting graph: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error exporting graph: {str(e)}")

@router.delete("/")
async def clear_user_graph(
    ontology_id: Optional[str] = None,
    document_ids: Optional[List[str]] = None,
    confirm: bool = False,
    current_user: dict = Depends(get_current_user)
):
    """Clear user's knowledge graph data (with confirmation)"""
    try:
        if not confirm:
            raise HTTPException(status_code=400, detail="Must confirm deletion with confirm=true")
        
        kg_service = KnowledgeGraphService()
        
        result = await kg_service.clear_user_graph(
            user_id=current_user["id"],
            ontology_id=ontology_id,
            document_ids=document_ids
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error clearing graph: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error clearing graph: {str(e)}")