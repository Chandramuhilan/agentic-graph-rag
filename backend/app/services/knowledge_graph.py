"""
Knowledge Graph Service - Neo4j integration for graph operations.

Provides graph-based search, entity management, and relationship traversal.
"""

import logging
from typing import List, Optional, Dict, Any, Set
from datetime import datetime

from app.services.database import get_neo4j_session
from app.utils.config import settings

logger = logging.getLogger(__name__)

class KnowledgeGraphService:
    """Service for knowledge graph operations using Neo4j"""
    
    def __init__(self):
        self.default_labels = {
            "Entity": "(:Entity)",
            "Document": "(:Document)", 
            "Chunk": "(:Chunk)",
            "Ontology": "(:Ontology)"
        }
    
    async def get_graph_statistics(
        self,
        user_id: str,
        ontology_id: Optional[str] = None,
        document_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Get comprehensive graph statistics"""
        
        try:
            async with get_neo4j_session() as session:
                # Build filter conditions
                where_conditions = [f"n.user_id = '{user_id}'"]
                if ontology_id:
                    where_conditions.append(f"n.ontology_id = '{ontology_id}'")
                if document_ids:
                    doc_filter = "', '".join(document_ids)
                    where_conditions.append(f"n.document_id IN ['{doc_filter}']")
                
                where_clause = " AND ".join(where_conditions)
                
                # Count nodes by type
                node_stats_query = f"""
                MATCH (n)
                WHERE {where_clause}
                RETURN labels(n) as node_type, count(n) as count
                """
                
                result = await session.run(node_stats_query)
                node_stats = {}
                total_nodes = 0
                
                async for record in result:
                    labels = record["node_type"]
                    count = record["count"]
                    key = labels[0] if labels else "Unknown"
                    node_stats[key] = count
                    total_nodes += count
                
                # Count relationships
                rel_stats_query = f"""
                MATCH (n)-[r]->(m)
                WHERE {where_clause.replace('n.', 'n.')} AND {where_clause.replace('n.', 'm.')}
                RETURN type(r) as rel_type, count(r) as count
                """
                
                result = await session.run(rel_stats_query)
                rel_stats = {}
                total_relationships = 0
                
                async for record in result:
                    rel_type = record["rel_type"]
                    count = record["count"]
                    rel_stats[rel_type] = count
                    total_relationships += count
                
                # Get connected components info
                components_query = f"""
                MATCH (n)
                WHERE {where_clause}
                WITH collect(n) as nodes
                CALL gds.graph.project('temp_graph', nodes, {{
                    relationshipQuery: 'MATCH (n)-[r]->(m) RETURN id(n) as source, id(m) as target'
                }})
                YIELD graphName
                CALL gds.wcc.stats(graphName)
                YIELD componentCount
                CALL gds.graph.drop(graphName)
                RETURN componentCount
                """
                
                try:
                    result = await session.run(components_query)
                    record = await result.single()
                    component_count = record["componentCount"] if record else 1
                except:
                    component_count = 1  # Fallback if GDS not available
                
                return {
                    "total_nodes": total_nodes,
                    "total_relationships": total_relationships,
                    "node_types": node_stats,
                    "relationship_types": rel_stats,
                    "connected_components": component_count,
                    "graph_density": total_relationships / (total_nodes * (total_nodes - 1)) if total_nodes > 1 else 0,
                    "average_degree": (2 * total_relationships) / total_nodes if total_nodes > 0 else 0
                }
        
        except Exception as e:
            logger.error(f"Error getting graph statistics: {e}")
            return {
                "total_nodes": 0,
                "total_relationships": 0,
                "node_types": {},
                "relationship_types": {},
                "connected_components": 0,
                "graph_density": 0,
                "average_degree": 0
            }
    
    async def list_entities(
        self,
        user_id: str,
        skip: int = 0,
        limit: int = 100,
        entity_type: Optional[str] = None,
        ontology_id: Optional[str] = None,
        document_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """List entities with filtering options"""
        
        try:
            async with get_neo4j_session() as session:
                # Build query
                where_conditions = [f"e.user_id = '{user_id}'"]
                
                if entity_type:
                    where_conditions.append(f"e.type = '{entity_type}'")
                if ontology_id:
                    where_conditions.append(f"e.ontology_id = '{ontology_id}'")
                if document_ids:
                    doc_filter = "', '".join(document_ids)
                    where_conditions.append(f"e.document_id IN ['{doc_filter}']")
                
                where_clause = " AND ".join(where_conditions)
                
                query = f"""
                MATCH (e:Entity)
                WHERE {where_clause}
                RETURN e.id as id, e.name as name, e.type as type,
                       e.description as description, e.properties as properties,
                       e.document_id as document_id, e.confidence as confidence
                ORDER BY e.name
                SKIP {skip} LIMIT {limit}
                """
                
                result = await session.run(query)
                entities = []
                
                async for record in result:
                    entities.append({
                        "id": record["id"],
                        "name": record["name"],
                        "type": record["type"],
                        "description": record["description"],
                        "properties": record["properties"] or {},
                        "document_id": record["document_id"],
                        "confidence": record["confidence"] or 0.8
                    })
                
                return entities
        
        except Exception as e:
            logger.error(f"Error listing entities: {e}")
            return []
    
    async def get_entity_relationships(
        self,
        entity_id: str,
        user_id: str,
        max_depth: int = 2,
        relationship_types: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Get entity and its relationships up to max_depth"""
        
        try:
            async with get_neo4j_session() as session:
                # Build relationship type filter
                rel_filter = ""
                if relationship_types:
                    rel_types = "|".join(relationship_types)
                    rel_filter = f":{rel_types}"
                
                query = f"""
                MATCH path = (e:Entity {{id: '{entity_id}', user_id: '{user_id}'}})-[r{rel_filter}*1..{max_depth}]-(connected)
                WITH e, path, connected, relationships(path) as rels
                RETURN 
                    e.id as source_id, e.name as source_name, e.type as source_type,
                    connected.id as target_id, connected.name as target_name, connected.type as target_type,
                    [rel in rels | {{type: type(rel), properties: properties(rel)}}] as relationships,
                    length(path) as distance
                ORDER BY distance, target_name
                LIMIT 100
                """
                
                result = await session.run(query)
                
                # Build graph structure
                entity_info = None
                connections = []
                
                async for record in result:
                    if entity_info is None:
                        entity_info = {
                            "id": record["source_id"],
                            "name": record["source_name"],
                            "type": record["source_type"]
                        }
                    
                    connections.append({
                        "target": {
                            "id": record["target_id"],
                            "name": record["target_name"],
                            "type": record["target_type"]
                        },
                        "relationships": record["relationships"],
                        "distance": record["distance"]
                    })
                
                return {
                    "entity": entity_info,
                    "connections": connections,
                    "total_connections": len(connections)
                }
        
        except Exception as e:
            logger.error(f"Error getting entity relationships: {e}")
            return {"entity": None, "connections": [], "total_connections": 0}
    
    async def graph_search(
        self,
        query: str,
        filters: Dict[str, Any],
        max_depth: int = 3,
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """Search graph using traversal patterns"""
        
        try:
            async with get_neo4j_session() as session:
                # Extract search terms (simple keyword extraction)
                search_terms = query.lower().split()
                
                # Build filter conditions
                filter_conditions = []
                if "user_id" in filters:
                    filter_conditions.append(f"n.user_id = '{filters['user_id']}'")
                if "ontology_id" in filters:
                    filter_conditions.append(f"n.ontology_id = '{filters['ontology_id']}'")
                if "document_ids" in filters:
                    doc_filter = "', '".join(filters['document_ids'])
                    filter_conditions.append(f"n.document_id IN ['{doc_filter}']")
                
                filter_clause = " AND ".join(filter_conditions) if filter_conditions else "true"
                
                # Search for entities matching query terms
                search_query = f"""
                MATCH (n:Entity)
                WHERE {filter_clause}
                AND (toLower(n.name) CONTAINS $term0 
                     OR toLower(n.description) CONTAINS $term0)
                RETURN n.id as id, n.name as name, n.type as type,
                       n.description as description, n.confidence as confidence,
                       n.document_id as document_id,
                       1.0 as relevance_score
                ORDER BY relevance_score DESC
                LIMIT {top_k}
                """
                
                # Use first search term for simplicity
                search_term = search_terms[0] if search_terms else query.lower()
                
                result = await session.run(search_query, term0=search_term)
                results = []
                
                async for record in result:
                    results.append({
                        "id": record["id"],
                        "type": "entity",
                        "content": f"Entity: {record['name']} ({record['type']})",
                        "text": record["description"] or f"Entity of type {record['type']}",
                        "metadata": {
                            "entity_id": record["id"],
                            "entity_name": record["name"],
                            "entity_type": record["type"],
                            "document_id": record["document_id"],
                            "source": "knowledge_graph"
                        },
                        "score": record["relevance_score"],
                        "confidence": record["confidence"] or 0.8
                    })
                
                return results
        
        except Exception as e:
            logger.error(f"Error in graph search: {e}")
            return []
    
    async def entity_search(
        self,
        query: str,
        filters: Dict[str, Any],
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """Search specifically for entities"""
        
        try:
            async with get_neo4j_session() as session:
                # Build filter conditions
                filter_conditions = []
                if "user_id" in filters:
                    filter_conditions.append(f"e.user_id = '{filters['user_id']}'")
                if "ontology_id" in filters:
                    filter_conditions.append(f"e.ontology_id = '{filters['ontology_id']}'")
                if "document_ids" in filters:
                    doc_filter = "', '".join(filters['document_ids'])
                    filter_conditions.append(f"e.document_id IN ['{doc_filter}']")
                
                filter_clause = " AND ".join(filter_conditions) if filter_conditions else "true"
                
                # Entity search with fuzzy matching
                search_query = f"""
                MATCH (e:Entity)
                WHERE {filter_clause}
                AND (toLower(e.name) CONTAINS toLower($query)
                     OR toLower(e.description) CONTAINS toLower($query)
                     OR toLower(e.type) CONTAINS toLower($query))
                WITH e, 
                     CASE 
                         WHEN toLower(e.name) = toLower($query) THEN 1.0
                         WHEN toLower(e.name) CONTAINS toLower($query) THEN 0.8
                         WHEN toLower(e.description) CONTAINS toLower($query) THEN 0.6
                         ELSE 0.4
                     END as relevance_score
                RETURN e.id as id, e.name as name, e.type as type,
                       e.description as description, e.properties as properties,
                       e.document_id as document_id, e.confidence as confidence,
                       relevance_score
                ORDER BY relevance_score DESC, e.name
                LIMIT {top_k}
                """
                
                result = await session.run(search_query, query=query)
                results = []
                
                async for record in result:
                    results.append({
                        "id": record["id"],
                        "type": "entity",
                        "content": f"Entity: {record['name']} - {record['description'] or 'No description'}",
                        "text": record["description"] or f"Entity of type {record['type']}",
                        "metadata": {
                            "entity_id": record["id"],
                            "entity_name": record["name"],
                            "entity_type": record["type"],
                            "properties": record["properties"] or {},
                            "document_id": record["document_id"],
                            "source": "entity_search"
                        },
                        "score": record["relevance_score"],
                        "confidence": record["confidence"] or 0.8
                    })
                
                return results
        
        except Exception as e:
            logger.error(f"Error in entity search: {e}")
            return []
    
    async def create_entity(
        self,
        name: str,
        entity_type: str,
        user_id: str,
        description: Optional[str] = None,
        properties: Optional[Dict[str, Any]] = None,
        document_id: Optional[str] = None,
        ontology_id: Optional[str] = None,
        confidence: float = 0.8
    ) -> str:
        """Create a new entity in the knowledge graph"""
        
        try:
            async with get_neo4j_session() as session:
                entity_id = f"entity_{int(datetime.utcnow().timestamp())}"
                
                query = """
                CREATE (e:Entity {
                    id: $entity_id,
                    name: $name,
                    type: $entity_type,
                    description: $description,
                    properties: $properties,
                    user_id: $user_id,
                    document_id: $document_id,
                    ontology_id: $ontology_id,
                    confidence: $confidence,
                    created_at: datetime()
                })
                RETURN e.id as id
                """
                
                result = await session.run(
                    query,
                    entity_id=entity_id,
                    name=name,
                    entity_type=entity_type,
                    description=description,
                    properties=properties or {},
                    user_id=user_id,
                    document_id=document_id,
                    ontology_id=ontology_id,
                    confidence=confidence
                )
                
                record = await result.single()
                return record["id"]
        
        except Exception as e:
            logger.error(f"Error creating entity: {e}")
            raise
    
    async def create_relationship(
        self,
        source_id: str,
        target_id: str,
        relationship_type: str,
        user_id: str,
        properties: Optional[Dict[str, Any]] = None,
        confidence: float = 0.8
    ) -> bool:
        """Create a relationship between two entities"""
        
        try:
            async with get_neo4j_session() as session:
                query = f"""
                MATCH (source:Entity {{id: $source_id, user_id: $user_id}})
                MATCH (target:Entity {{id: $target_id, user_id: $user_id}})
                CREATE (source)-[r:{relationship_type} {{
                    properties: $properties,
                    confidence: $confidence,
                    created_at: datetime()
                }}]->(target)
                RETURN r
                """
                
                result = await session.run(
                    query,
                    source_id=source_id,
                    target_id=target_id,
                    properties=properties or {},
                    confidence=confidence,
                    user_id=user_id
                )
                
                record = await result.single()
                return record is not None
        
        except Exception as e:
            logger.error(f"Error creating relationship: {e}")
            return False
    
    async def delete_entity(self, entity_id: str, user_id: str) -> bool:
        """Delete an entity and all its relationships"""
        
        try:
            async with get_neo4j_session() as session:
                query = """
                MATCH (e:Entity {id: $entity_id, user_id: $user_id})
                DETACH DELETE e
                RETURN count(e) as deleted_count
                """
                
                result = await session.run(query, entity_id=entity_id, user_id=user_id)
                record = await result.single()
                
                return record["deleted_count"] > 0
        
        except Exception as e:
            logger.error(f"Error deleting entity: {e}")
            return False
    
    async def update_entity(
        self,
        entity_id: str,
        user_id: str,
        updates: Dict[str, Any]
    ) -> bool:
        """Update entity properties"""
        
        try:
            async with get_neo4j_session() as session:
                # Build SET clause
                set_clauses = []
                params = {"entity_id": entity_id, "user_id": user_id}
                
                for key, value in updates.items():
                    param_name = f"new_{key}"
                    set_clauses.append(f"e.{key} = ${param_name}")
                    params[param_name] = value
                
                if not set_clauses:
                    return True
                
                set_clause = ", ".join(set_clauses)
                
                query = f"""
                MATCH (e:Entity {{id: $entity_id, user_id: $user_id}})
                SET {set_clause}, e.updated_at = datetime()
                RETURN e
                """
                
                result = await session.run(query, **params)
                record = await result.single()
                
                return record is not None
        
        except Exception as e:
            logger.error(f"Error updating entity: {e}")
            return False
    
    async def get_schema_info(self, user_id: str) -> Dict[str, Any]:
        """Get schema information for user's graph"""
        
        try:
            async with get_neo4j_session() as session:
                # Get node labels
                labels_query = f"""
                MATCH (n)
                WHERE n.user_id = '{user_id}'
                RETURN DISTINCT labels(n) as node_labels, count(n) as count
                """
                
                result = await session.run(labels_query)
                node_types = {}
                
                async for record in result:
                    labels = record["node_labels"]
                    count = record["count"]
                    key = labels[0] if labels else "Unknown"
                    node_types[key] = count
                
                # Get relationship types
                rels_query = f"""
                MATCH (n)-[r]->(m)
                WHERE n.user_id = '{user_id}' AND m.user_id = '{user_id}'
                RETURN DISTINCT type(r) as rel_type, count(r) as count
                """
                
                result = await session.run(rels_query)
                relationship_types = {}
                
                async for record in result:
                    rel_type = record["rel_type"]
                    count = record["count"]
                    relationship_types[rel_type] = count
                
                return {
                    "node_types": node_types,
                    "relationship_types": relationship_types,
                    "total_nodes": sum(node_types.values()),
                    "total_relationships": sum(relationship_types.values())
                }
        
        except Exception as e:
            logger.error(f"Error getting schema info: {e}")
            return {
                "node_types": {},
                "relationship_types": {},
                "total_nodes": 0,
                "total_relationships": 0
            }