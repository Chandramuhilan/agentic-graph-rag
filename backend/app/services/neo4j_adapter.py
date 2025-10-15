"""
Neo4j Adapter implementing GraphDatabaseInterface
Provides Cypher-based graph operations
"""
import logging
from typing import List, Dict, Any, Optional
from neo4j import AsyncGraphDatabase, AsyncDriver, AsyncSession
from app.services.graph_db_interface import GraphDatabaseInterface, QueryLanguage
from app.utils.config import settings

logger = logging.getLogger(__name__)


class Neo4jAdapter(GraphDatabaseInterface):
    """Neo4j implementation of graph database interface"""
    
    def __init__(self):
        self.driver: Optional[AsyncDriver] = None
        self.uri = settings.NEO4J_URI
        self.user = settings.NEO4J_USER
        self.password = settings.NEO4J_PASSWORD
    
    async def connect(self) -> None:
        """Establish connection to Neo4j"""
        try:
            self.driver = AsyncGraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password)
            )
            # Verify connectivity
            await self.driver.verify_connectivity()
            logger.info(f"Connected to Neo4j at {self.uri}")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Close connection to Neo4j"""
        if self.driver:
            await self.driver.close()
            logger.info("Disconnected from Neo4j")
    
    async def health_check(self) -> bool:
        """Check if Neo4j is healthy"""
        try:
            if not self.driver:
                return False
            await self.driver.verify_connectivity()
            return True
        except:
            return False
    
    def get_query_language(self) -> QueryLanguage:
        """Neo4j uses Cypher"""
        return QueryLanguage.CYPHER
    
    # Node Operations
    
    async def create_node(
        self,
        labels: List[str],
        properties: Dict[str, Any]
    ) -> str:
        """Create a node with labels and properties"""
        label_str = ':'.join(labels)
        query = f"CREATE (n:{label_str} $props) RETURN elementId(n) as id"
        
        async with self.driver.session() as session:
            result = await session.run(query, props=properties)
            record = await result.single()
            return record['id']
    
    async def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Get node by ID"""
        query = """
        MATCH (n)
        WHERE elementId(n) = $node_id
        RETURN n, labels(n) as labels, elementId(n) as id
        """
        
        async with self.driver.session() as session:
            result = await session.run(query, node_id=node_id)
            record = await result.single()
            
            if not record:
                return None
            
            node = dict(record['n'])
            node['id'] = record['id']
            node['labels'] = record['labels']
            return node
    
    async def update_node(
        self,
        node_id: str,
        properties: Dict[str, Any]
    ) -> bool:
        """Update node properties"""
        query = """
        MATCH (n)
        WHERE elementId(n) = $node_id
        SET n += $props
        RETURN n
        """
        
        async with self.driver.session() as session:
            result = await session.run(query, node_id=node_id, props=properties)
            record = await result.single()
            return record is not None
    
    async def delete_node(self, node_id: str) -> bool:
        """Delete a node and its relationships"""
        query = """
        MATCH (n)
        WHERE elementId(n) = $node_id
        DETACH DELETE n
        """
        
        async with self.driver.session() as session:
            await session.run(query, node_id=node_id)
            return True
    
    async def find_nodes(
        self,
        labels: Optional[List[str]] = None,
        properties: Optional[Dict[str, Any]] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Find nodes matching criteria"""
        label_str = f":{':'.join(labels)}" if labels else ""
        
        where_clauses = []
        params = {'limit': limit}
        
        if properties:
            for key, value in properties.items():
                param_name = f"prop_{key}"
                where_clauses.append(f"n.{key} = ${param_name}")
                params[param_name] = value
        
        where_str = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        
        query = f"""
        MATCH (n{label_str})
        {where_str}
        RETURN n, labels(n) as labels, elementId(n) as id
        LIMIT $limit
        """
        
        async with self.driver.session() as session:
            result = await session.run(query, **params)
            nodes = []
            async for record in result:
                node = dict(record['n'])
                node['id'] = record['id']
                node['labels'] = record['labels']
                nodes.append(node)
            return nodes
    
    # Relationship Operations
    
    async def create_relationship(
        self,
        source_id: str,
        target_id: str,
        rel_type: str,
        properties: Optional[Dict[str, Any]] = None
    ) -> str:
        """Create relationship between nodes"""
        props = properties or {}
        query = f"""
        MATCH (a), (b)
        WHERE elementId(a) = $source_id AND elementId(b) = $target_id
        CREATE (a)-[r:{rel_type} $props]->(b)
        RETURN elementId(r) as id
        """
        
        async with self.driver.session() as session:
            result = await session.run(
                query,
                source_id=source_id,
                target_id=target_id,
                props=props
            )
            record = await result.single()
            return record['id'] if record else None
    
    async def get_relationships(
        self,
        node_id: str,
        direction: str = "both",
        rel_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Get relationships for a node"""
        type_filter = f":{':'.join(rel_types)}" if rel_types else ""
        
        if direction == "out":
            pattern = f"(n)-[r{type_filter}]->()"
        elif direction == "in":
            pattern = f"()-[r{type_filter}]->(n)"
        else:  # both
            pattern = f"(n)-[r{type_filter}]-()"
        
        query = f"""
        MATCH {pattern}
        WHERE elementId(n) = $node_id
        RETURN r, type(r) as type, elementId(r) as id,
               elementId(startNode(r)) as source_id,
               elementId(endNode(r)) as target_id
        """
        
        async with self.driver.session() as session:
            result = await session.run(query, node_id=node_id)
            rels = []
            async for record in result:
                rel = dict(record['r'])
                rel.update({
                    'id': record['id'],
                    'type': record['type'],
                    'source_id': record['source_id'],
                    'target_id': record['target_id']
                })
                rels.append(rel)
            return rels
    
    async def delete_relationship(self, rel_id: str) -> bool:
        """Delete a relationship"""
        query = """
        MATCH ()-[r]->()
        WHERE elementId(r) = $rel_id
        DELETE r
        """
        
        async with self.driver.session() as session:
            await session.run(query, rel_id=rel_id)
            return True
    
    # Query Operations
    
    async def execute_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute Cypher query"""
        async with self.driver.session() as session:
            result = await session.run(query, **(parameters or {}))
            return [dict(record) async for record in result]
    
    # Graph Traversal
    
    async def shortest_path(
        self,
        source_id: str,
        target_id: str,
        max_depth: int = 5,
        rel_types: Optional[List[str]] = None
    ) -> Optional[List[Dict[str, Any]]]:
        """Find shortest path between two nodes"""
        type_filter = f":{':'.join(rel_types)}" if rel_types else ""
        
        query = f"""
        MATCH (start), (end),
              path = shortestPath((start)-[{type_filter}*..{max_depth}]-(end))
        WHERE elementId(start) = $source_id AND elementId(end) = $target_id
        RETURN nodes(path) as nodes, relationships(path) as rels
        """
        
        async with self.driver.session() as session:
            result = await session.run(
                query,
                source_id=source_id,
                target_id=target_id
            )
            record = await result.single()
            
            if not record:
                return None
            
            path = []
            nodes = record['nodes']
            rels = record['rels']
            
            for i, node in enumerate(nodes):
                path.append({
                    'type': 'node',
                    'data': dict(node),
                    'labels': list(node.labels)
                })
                if i < len(rels):
                    path.append({
                        'type': 'relationship',
                        'data': dict(rels[i]),
                        'rel_type': rels[i].type
                    })
            
            return path
    
    async def neighbors(
        self,
        node_id: str,
        depth: int = 1,
        rel_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Get neighboring nodes"""
        type_filter = f":{':'.join(rel_types)}" if rel_types else ""
        
        query = f"""
        MATCH (n)-[{type_filter}*1..{depth}]-(neighbor)
        WHERE elementId(n) = $node_id
        RETURN DISTINCT neighbor, labels(neighbor) as labels, elementId(neighbor) as id
        """
        
        async with self.driver.session() as session:
            result = await session.run(query, node_id=node_id)
            neighbors = []
            async for record in result:
                node = dict(record['neighbor'])
                node['id'] = record['id']
                node['labels'] = record['labels']
                neighbors.append(node)
            return neighbors
    
    async def subgraph(
        self,
        node_ids: List[str],
        depth: int = 1
    ) -> Dict[str, Any]:
        """Extract subgraph around nodes"""
        query = f"""
        MATCH (n)
        WHERE elementId(n) IN $node_ids
        CALL {{
            WITH n
            MATCH path = (n)-[*0..{depth}]-(m)
            RETURN nodes(path) as path_nodes, relationships(path) as path_rels
        }}
        WITH collect(DISTINCT path_nodes) as all_nodes,
             collect(DISTINCT path_rels) as all_rels
        RETURN all_nodes, all_rels
        """
        
        async with self.driver.session() as session:
            result = await session.run(query, node_ids=node_ids)
            record = await result.single()
            
            nodes = []
            relationships = []
            
            if record:
                for node_list in record['all_nodes']:
                    for node in node_list:
                        nodes.append({
                            'id': node.element_id,
                            'labels': list(node.labels),
                            'properties': dict(node)
                        })
                
                for rel_list in record['all_rels']:
                    for rel in rel_list:
                        relationships.append({
                            'id': rel.element_id,
                            'type': rel.type,
                            'properties': dict(rel),
                            'source_id': rel.start_node.element_id,
                            'target_id': rel.end_node.element_id
                        })
            
            return {
                'nodes': nodes,
                'relationships': relationships
            }
    
    # Batch Operations
    
    async def batch_create_nodes(
        self,
        nodes: List[Dict[str, Any]]
    ) -> List[str]:
        """Create multiple nodes in batch"""
        query = """
        UNWIND $nodes as node_data
        CALL {
            WITH node_data
            CALL apoc.create.node(node_data.labels, node_data.properties) YIELD node
            RETURN elementId(node) as id
        }
        RETURN collect(id) as ids
        """
        
        async with self.driver.session() as session:
            result = await session.run(query, nodes=nodes)
            record = await result.single()
            return record['ids'] if record else []
    
    async def batch_create_relationships(
        self,
        relationships: List[Dict[str, Any]]
    ) -> List[str]:
        """Create multiple relationships in batch"""
        query = """
        UNWIND $rels as rel_data
        MATCH (a), (b)
        WHERE elementId(a) = rel_data.source_id AND elementId(b) = rel_data.target_id
        CALL apoc.create.relationship(a, rel_data.type, rel_data.properties, b) YIELD rel
        RETURN collect(elementId(rel)) as ids
        """
        
        async with self.driver.session() as session:
            result = await session.run(query, rels=relationships)
            record = await result.single()
            return record['ids'] if record else []
    
    # Metadata
    
    async def get_node_count(
        self,
        labels: Optional[List[str]] = None
    ) -> int:
        """Get count of nodes"""
        label_str = f":{':'.join(labels)}" if labels else ""
        query = f"MATCH (n{label_str}) RETURN count(n) as count"
        
        async with self.driver.session() as session:
            result = await session.run(query)
            record = await result.single()
            return record['count']
    
    async def get_relationship_count(
        self,
        rel_types: Optional[List[str]] = None
    ) -> int:
        """Get count of relationships"""
        type_filter = f":{':'.join(rel_types)}" if rel_types else ""
        query = f"MATCH ()-[r{type_filter}]->() RETURN count(r) as count"
        
        async with self.driver.session() as session:
            result = await session.run(query)
            record = await result.single()
            return record['count']
    
    async def get_labels(self) -> List[str]:
        """Get all node labels"""
        query = "CALL db.labels()"
        
        async with self.driver.session() as session:
            result = await session.run(query)
            return [record['label'] async for record in result]
    
    async def get_relationship_types(self) -> List[str]:
        """Get all relationship types"""
        query = "CALL db.relationshipTypes()"
        
        async with self.driver.session() as session:
            result = await session.run(query)
            return [record['relationshipType'] async for record in result]
    
    async def get_schema(self) -> Dict[str, Any]:
        """Get graph schema"""
        query = "CALL db.schema.visualization()"
        
        async with self.driver.session() as session:
            result = await session.run(query)
            record = await result.single()
            
            return {
                'nodes': record['nodes'],
                'relationships': record['relationships']
            } if record else {'nodes': [], 'relationships': []}
    
    # Indexing
    
    async def create_index(
        self,
        label: str,
        property: str
    ) -> bool:
        """Create index on node property"""
        query = f"CREATE INDEX FOR (n:{label}) ON (n.{property})"
        
        async with self.driver.session() as session:
            await session.run(query)
            return True
    
    async def list_indexes(self) -> List[Dict[str, Any]]:
        """List all indexes"""
        query = "SHOW INDEXES"
        
        async with self.driver.session() as session:
            result = await session.run(query)
            return [dict(record) async for record in result]
    
    # Transaction Support
    
    async def begin_transaction(self) -> AsyncSession:
        """Begin a new transaction"""
        session = self.driver.session()
        tx = await session.begin_transaction()
        return tx
    
    async def commit_transaction(self, transaction: AsyncSession) -> bool:
        """Commit a transaction"""
        await transaction.commit()
        await transaction.close()
        return True
    
    async def rollback_transaction(self, transaction: AsyncSession) -> bool:
        """Rollback a transaction"""
        await transaction.rollback()
        await transaction.close()
        return True
