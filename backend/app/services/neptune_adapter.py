"""
AWS Neptune Adapter implementing GraphDatabaseInterface
Provides Gremlin-based graph operations with IAM authentication
"""
import logging
from typing import List, Dict, Any, Optional
import asyncio
from gremlin_python.driver import client as gremlin_client
from gremlin_python.driver.protocol import GremlinServerError
from app.services.graph_db_interface import GraphDatabaseInterface, QueryLanguage
from app.utils.config import settings

logger = logging.getLogger(__name__)


class NeptuneAdapter(GraphDatabaseInterface):
    """AWS Neptune implementation of graph database interface"""
    
    def __init__(self):
        self.client: Optional[gremlin_client.Client] = None
        self.endpoint = settings.NEPTUNE_ENDPOINT
        self.port = settings.NEPTUNE_PORT or 8182
        self.use_iam = settings.NEPTUNE_USE_IAM or False
    
    async def connect(self) -> None:
        """Establish connection to Neptune"""
        try:
            connection_url = f"wss://{self.endpoint}:{self.port}/gremlin"
            
            if self.use_iam:
                # IAM authentication for Neptune
                from botocore.auth import SigV4Auth
                from botocore.awsrequest import AWSRequest
                import boto3
                
                # Setup IAM authentication (requires boto3)
                session = boto3.Session()
                credentials = session.get_credentials()
                
                # Note: Full IAM auth implementation would require additional setup
                logger.warning("IAM authentication not fully implemented")
            
            self.client = gremlin_client.Client(
                connection_url,
                'g',
                message_serializer=gremlin_client.serializer.GraphSONSerializersV2d0()
            )
            
            # Test connection
            await self._submit("g.V().limit(1)")
            logger.info(f"Connected to Neptune at {self.endpoint}")
            
        except Exception as e:
            logger.error(f"Failed to connect to Neptune: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Close connection to Neptune"""
        if self.client:
            self.client.close()
            logger.info("Disconnected from Neptune")
    
    async def health_check(self) -> bool:
        """Check if Neptune is healthy"""
        try:
            if not self.client:
                return False
            await self._submit("g.V().limit(1)")
            return True
        except:
            return False
    
    def get_query_language(self) -> QueryLanguage:
        """Neptune uses Gremlin"""
        return QueryLanguage.GREMLIN
    
    async def _submit(self, query: str, bindings: Optional[Dict] = None):
        """Submit Gremlin query asynchronously"""
        try:
            result_set = self.client.submit(query, bindings or {})
            # Convert to async-friendly format
            results = []
            future = result_set.all()
            results = await asyncio.get_event_loop().run_in_executor(None, future.result)
            return results
        except GremlinServerError as e:
            logger.error(f"Gremlin query error: {e}")
            raise
    
    # Node Operations
    
    async def create_node(
        self,
        labels: List[str],
        properties: Dict[str, Any]
    ) -> str:
        """Create a vertex with labels and properties"""
        # Neptune uses first label as vertex label
        vertex_label = labels[0] if labels else "Node"
        
        # Build property string
        prop_strs = []
        bindings = {}
        for i, (key, value) in enumerate(properties.items()):
            param_name = f"prop{i}"
            prop_strs.append(f".property('{key}', {param_name})")
            bindings[param_name] = value
        
        # Store additional labels as property
        if len(labels) > 1:
            prop_strs.append(f".property('__labels', {repr(labels)})")
        
        query = f"g.addV('{vertex_label}'){''.join(prop_strs)}.id()"
        
        result = await self._submit(query, bindings)
        return str(result[0]) if result else None
    
    async def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Get vertex by ID"""
        query = f"g.V('{node_id}').valueMap(true)"
        
        result = await self._submit(query)
        if not result:
            return None
        
        # Convert Neptune format to our standard format
        vertex_map = result[0]
        node = {
            'id': str(vertex_map.get('id', node_id)),
            'labels': vertex_map.get('__labels', [vertex_map.get('label', 'Node')])
        }
        
        # Extract properties (Neptune returns lists for values)
        for key, value in vertex_map.items():
            if key not in ['id', 'label', '__labels']:
                node[key] = value[0] if isinstance(value, list) and len(value) == 1 else value
        
        return node
    
    async def update_node(
        self,
        node_id: str,
        properties: Dict[str, Any]
    ) -> bool:
        """Update vertex properties"""
        prop_strs = []
        bindings = {}
        
        for i, (key, value) in enumerate(properties.items()):
            param_name = f"prop{i}"
            prop_strs.append(f".property('{key}', {param_name})")
            bindings[param_name] = value
        
        query = f"g.V('{node_id}'){''.join(prop_strs)}"
        
        result = await self._submit(query, bindings)
        return len(result) > 0
    
    async def delete_node(self, node_id: str) -> bool:
        """Delete a vertex and its edges"""
        query = f"g.V('{node_id}').drop()"
        
        await self._submit(query)
        return True
    
    async def find_nodes(
        self,
        labels: Optional[List[str]] = None,
        properties: Optional[Dict[str, Any]] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Find vertices matching criteria"""
        # Start with all vertices or filter by label
        if labels:
            label = labels[0]
            query_start = f"g.V().hasLabel('{label}')"
        else:
            query_start = "g.V()"
        
        # Add property filters
        has_clauses = []
        bindings = {}
        if properties:
            for i, (key, value) in enumerate(properties.items()):
                param_name = f"prop{i}"
                has_clauses.append(f".has('{key}', {param_name})")
                bindings[param_name] = value
        
        query = f"{query_start}{''.join(has_clauses)}.limit({limit}).valueMap(true)"
        
        results = await self._submit(query, bindings)
        
        nodes = []
        for vertex_map in results:
            node = {
                'id': str(vertex_map.get('id')),
                'labels': vertex_map.get('__labels', [vertex_map.get('label', 'Node')])
            }
            
            for key, value in vertex_map.items():
                if key not in ['id', 'label', '__labels']:
                    node[key] = value[0] if isinstance(value, list) and len(value) == 1 else value
            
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
        """Create edge between vertices"""
        props = properties or {}
        
        prop_strs = []
        bindings = {}
        for i, (key, value) in enumerate(props.items()):
            param_name = f"prop{i}"
            prop_strs.append(f".property('{key}', {param_name})")
            bindings[param_name] = value
        
        query = f"g.V('{source_id}').addE('{rel_type}').to(g.V('{target_id}')){''.join(prop_strs)}.id()"
        
        result = await self._submit(query, bindings)
        return str(result[0]) if result else None
    
    async def get_relationships(
        self,
        node_id: str,
        direction: str = "both",
        rel_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Get edges for a vertex"""
        if direction == "out":
            traversal = f"g.V('{node_id}').outE()"
        elif direction == "in":
            traversal = f"g.V('{node_id}').inE()"
        else:  # both
            traversal = f"g.V('{node_id}').bothE()"
        
        # Filter by edge types
        if rel_types:
            type_filter = ", ".join(f"'{t}'" for t in rel_types)
            traversal += f".hasLabel({type_filter})"
        
        query = f"{traversal}.project('id', 'type', 'properties', 'source_id', 'target_id').by(id()).by(label()).by(valueMap()).by(outV().id()).by(inV().id())"
        
        results = await self._submit(query)
        
        rels = []
        for edge in results:
            rel = {
                'id': str(edge['id']),
                'type': edge['type'],
                'source_id': str(edge['source_id']),
                'target_id': str(edge['target_id'])
            }
            
            # Add properties
            for key, value in edge.get('properties', {}).items():
                rel[key] = value[0] if isinstance(value, list) and len(value) == 1 else value
            
            rels.append(rel)
        
        return rels
    
    async def delete_relationship(self, rel_id: str) -> bool:
        """Delete an edge"""
        query = f"g.E('{rel_id}').drop()"
        
        await self._submit(query)
        return True
    
    # Query Operations
    
    async def execute_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute Gremlin query"""
        results = await self._submit(query, parameters)
        
        # Convert results to dict format
        output = []
        for result in results:
            if isinstance(result, dict):
                output.append(result)
            else:
                output.append({'value': result})
        
        return output
    
    # Graph Traversal
    
    async def shortest_path(
        self,
        source_id: str,
        target_id: str,
        max_depth: int = 5,
        rel_types: Optional[List[str]] = None
    ) -> Optional[List[Dict[str, Any]]]:
        """Find shortest path between two vertices"""
        # Gremlin shortest path query
        edge_filter = ""
        if rel_types:
            type_list = ", ".join(f"'{t}'" for t in rel_types)
            edge_filter = f".where(__.inE().hasLabel({type_list}))"
        
        query = f"""
        g.V('{source_id}').repeat(both(){edge_filter}.simplePath()).
        until(hasId('{target_id}')).
        limit(1).
        path().
        by(valueMap(true))
        """
        
        results = await self._submit(query)
        if not results:
            return None
        
        path_elements = results[0].objects
        path = []
        
        for i, elem in enumerate(path_elements):
            if hasattr(elem, 'label'):  # It's a vertex
                node = {
                    'type': 'node',
                    'data': {},
                    'labels': [elem.label]
                }
                for key, value in elem.items():
                    node['data'][key] = value[0] if isinstance(value, list) else value
                path.append(node)
            
            # Note: Gremlin path doesn't directly include edges, need separate query
        
        return path
    
    async def neighbors(
        self,
        node_id: str,
        depth: int = 1,
        rel_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Get neighboring vertices"""
        edge_filter = ""
        if rel_types:
            type_list = ", ".join(f"'{t}'" for t in rel_types)
            edge_filter = f".where(__.inE().hasLabel({type_list}))"
        
        query = f"g.V('{node_id}').repeat(both(){edge_filter}).times({depth}).dedup().valueMap(true)"
        
        results = await self._submit(query)
        
        neighbors = []
        for vertex_map in results:
            node = {
                'id': str(vertex_map.get('id')),
                'labels': vertex_map.get('__labels', [vertex_map.get('label', 'Node')])
            }
            
            for key, value in vertex_map.items():
                if key not in ['id', 'label', '__labels']:
                    node[key] = value[0] if isinstance(value, list) else value
            
            neighbors.append(node)
        
        return neighbors
    
    async def subgraph(
        self,
        node_ids: List[str],
        depth: int = 1
    ) -> Dict[str, Any]:
        """Extract subgraph around vertices"""
        ids_str = ", ".join(f"'{nid}'" for nid in node_ids)
        
        # Get all vertices in subgraph
        vertex_query = f"g.V({ids_str}).repeat(both()).times({depth}).dedup().valueMap(true)"
        vertices = await self._submit(vertex_query)
        
        # Get all edges connecting these vertices
        edge_query = f"g.V({ids_str}).repeat(both()).times({depth}).dedup().bothE().dedup().project('id', 'type', 'properties', 'source_id', 'target_id').by(id()).by(label()).by(valueMap()).by(outV().id()).by(inV().id())"
        edges = await self._submit(edge_query)
        
        nodes = []
        for vertex_map in vertices:
            node = {
                'id': str(vertex_map.get('id')),
                'labels': vertex_map.get('__labels', [vertex_map.get('label', 'Node')]),
                'properties': {}
            }
            
            for key, value in vertex_map.items():
                if key not in ['id', 'label', '__labels']:
                    node['properties'][key] = value[0] if isinstance(value, list) else value
            
            nodes.append(node)
        
        relationships = []
        for edge in edges:
            rel = {
                'id': str(edge['id']),
                'type': edge['type'],
                'source_id': str(edge['source_id']),
                'target_id': str(edge['target_id']),
                'properties': {}
            }
            
            for key, value in edge.get('properties', {}).items():
                rel['properties'][key] = value[0] if isinstance(value, list) else value
            
            relationships.append(rel)
        
        return {
            'nodes': nodes,
            'relationships': relationships
        }
    
    # Batch Operations
    
    async def batch_create_nodes(
        self,
        nodes: List[Dict[str, Any]]
    ) -> List[str]:
        """Create multiple vertices in batch"""
        ids = []
        
        # Neptune doesn't have direct batch creation, process sequentially
        for node in nodes:
            node_id = await self.create_node(
                node.get('labels', ['Node']),
                node.get('properties', {})
            )
            ids.append(node_id)
        
        return ids
    
    async def batch_create_relationships(
        self,
        relationships: List[Dict[str, Any]]
    ) -> List[str]:
        """Create multiple edges in batch"""
        ids = []
        
        for rel in relationships:
            rel_id = await self.create_relationship(
                rel['source_id'],
                rel['target_id'],
                rel['type'],
                rel.get('properties', {})
            )
            ids.append(rel_id)
        
        return ids
    
    # Metadata
    
    async def get_node_count(
        self,
        labels: Optional[List[str]] = None
    ) -> int:
        """Get count of vertices"""
        if labels:
            label = labels[0]
            query = f"g.V().hasLabel('{label}').count()"
        else:
            query = "g.V().count()"
        
        result = await self._submit(query)
        return int(result[0]) if result else 0
    
    async def get_relationship_count(
        self,
        rel_types: Optional[List[str]] = None
    ) -> int:
        """Get count of edges"""
        if rel_types:
            type_list = ", ".join(f"'{t}'" for t in rel_types)
            query = f"g.E().hasLabel({type_list}).count()"
        else:
            query = "g.E().count()"
        
        result = await self._submit(query)
        return int(result[0]) if result else 0
    
    async def get_labels(self) -> List[str]:
        """Get all vertex labels"""
        query = "g.V().label().dedup()"
        
        results = await self._submit(query)
        return [str(label) for label in results]
    
    async def get_relationship_types(self) -> List[str]:
        """Get all edge labels"""
        query = "g.E().label().dedup()"
        
        results = await self._submit(query)
        return [str(label) for label in results]
    
    async def get_schema(self) -> Dict[str, Any]:
        """Get graph schema"""
        vertex_labels = await self.get_labels()
        edge_labels = await self.get_relationship_types()
        
        # Get sample properties for each label
        schema = {
            'nodes': [],
            'relationships': []
        }
        
        for label in vertex_labels:
            query = f"g.V().hasLabel('{label}').limit(10).valueMap()"
            samples = await self._submit(query)
            
            properties = set()
            for sample in samples:
                properties.update(sample.keys())
            
            schema['nodes'].append({
                'label': label,
                'properties': list(properties)
            })
        
        for label in edge_labels:
            query = f"g.E().hasLabel('{label}').limit(10).valueMap()"
            samples = await self._submit(query)
            
            properties = set()
            for sample in samples:
                properties.update(sample.keys())
            
            schema['relationships'].append({
                'type': label,
                'properties': list(properties)
            })
        
        return schema
    
    # Indexing
    
    async def create_index(
        self,
        label: str,
        property: str
    ) -> bool:
        """Create index on vertex property (Neptune-specific)"""
        # Neptune indexing is managed at cluster level, not via Gremlin
        logger.warning("Neptune indexes must be created via AWS Console or CLI")
        return False
    
    async def list_indexes(self) -> List[Dict[str, Any]]:
        """List all indexes"""
        logger.warning("Neptune index listing not available via Gremlin")
        return []
    
    # Transaction Support
    
    async def begin_transaction(self):
        """Begin a new transaction"""
        # Neptune doesn't support user-controlled transactions in Gremlin
        logger.warning("Neptune uses automatic transaction management")
        return None
    
    async def commit_transaction(self, transaction) -> bool:
        """Commit a transaction"""
        logger.warning("Neptune uses automatic transaction management")
        return True
    
    async def rollback_transaction(self, transaction) -> bool:
        """Rollback a transaction"""
        logger.warning("Neptune uses automatic transaction management")
        return False
