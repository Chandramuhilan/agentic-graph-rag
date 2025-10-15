"""
Abstract Graph Database Interface
Provides common interface for Neo4j and AWS Neptune
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum


class QueryLanguage(Enum):
    """Supported graph query languages"""
    CYPHER = "cypher"
    GREMLIN = "gremlin"


class GraphDatabaseInterface(ABC):
    """
    Abstract interface for graph database operations
    Implementations: Neo4jAdapter, NeptuneAdapter
    """
    
    @abstractmethod
    async def connect(self) -> None:
        """Establish connection to graph database"""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection to graph database"""
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """Check if database is healthy and accessible"""
        pass
    
    # Node Operations
    
    @abstractmethod
    async def create_node(
        self,
        labels: List[str],
        properties: Dict[str, Any]
    ) -> str:
        """
        Create a node in the graph
        
        Args:
            labels: Node labels/types
            properties: Node properties
            
        Returns:
            Node ID
        """
        pass
    
    @abstractmethod
    async def get_node(
        self,
        node_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get node by ID
        
        Args:
            node_id: Node identifier
            
        Returns:
            Node data or None
        """
        pass
    
    @abstractmethod
    async def update_node(
        self,
        node_id: str,
        properties: Dict[str, Any]
    ) -> bool:
        """
        Update node properties
        
        Args:
            node_id: Node identifier
            properties: Properties to update
            
        Returns:
            Success status
        """
        pass
    
    @abstractmethod
    async def delete_node(
        self,
        node_id: str
    ) -> bool:
        """
        Delete a node
        
        Args:
            node_id: Node identifier
            
        Returns:
            Success status
        """
        pass
    
    @abstractmethod
    async def find_nodes(
        self,
        labels: Optional[List[str]] = None,
        properties: Optional[Dict[str, Any]] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Find nodes matching criteria
        
        Args:
            labels: Filter by labels
            properties: Filter by properties
            limit: Maximum results
            
        Returns:
            List of matching nodes
        """
        pass
    
    # Relationship Operations
    
    @abstractmethod
    async def create_relationship(
        self,
        source_id: str,
        target_id: str,
        rel_type: str,
        properties: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Create relationship between nodes
        
        Args:
            source_id: Source node ID
            target_id: Target node ID
            rel_type: Relationship type
            properties: Optional relationship properties
            
        Returns:
            Relationship ID
        """
        pass
    
    @abstractmethod
    async def get_relationships(
        self,
        node_id: str,
        direction: str = "both",
        rel_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get relationships for a node
        
        Args:
            node_id: Node identifier
            direction: "in", "out", or "both"
            rel_types: Filter by relationship types
            
        Returns:
            List of relationships
        """
        pass
    
    @abstractmethod
    async def delete_relationship(
        self,
        rel_id: str
    ) -> bool:
        """
        Delete a relationship
        
        Args:
            rel_id: Relationship identifier
            
        Returns:
            Success status
        """
        pass
    
    # Query Operations
    
    @abstractmethod
    async def execute_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute native query (Cypher or Gremlin)
        
        Args:
            query: Query string
            parameters: Query parameters
            
        Returns:
            Query results
        """
        pass
    
    @abstractmethod
    def get_query_language(self) -> QueryLanguage:
        """Get the query language used by this database"""
        pass
    
    # Graph Traversal
    
    @abstractmethod
    async def shortest_path(
        self,
        source_id: str,
        target_id: str,
        max_depth: int = 5,
        rel_types: Optional[List[str]] = None
    ) -> Optional[List[Dict[str, Any]]]:
        """
        Find shortest path between two nodes
        
        Args:
            source_id: Start node
            target_id: End node
            max_depth: Maximum path length
            rel_types: Allowed relationship types
            
        Returns:
            Path as list of nodes and relationships, or None
        """
        pass
    
    @abstractmethod
    async def neighbors(
        self,
        node_id: str,
        depth: int = 1,
        rel_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get neighboring nodes up to specified depth
        
        Args:
            node_id: Starting node
            depth: Traversal depth
            rel_types: Filter by relationship types
            
        Returns:
            List of neighboring nodes
        """
        pass
    
    @abstractmethod
    async def subgraph(
        self,
        node_ids: List[str],
        depth: int = 1
    ) -> Dict[str, Any]:
        """
        Extract subgraph around nodes
        
        Args:
            node_ids: Center nodes
            depth: Expansion depth
            
        Returns:
            Subgraph with nodes and relationships
        """
        pass
    
    # Batch Operations
    
    @abstractmethod
    async def batch_create_nodes(
        self,
        nodes: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Create multiple nodes in batch
        
        Args:
            nodes: List of node specifications
            
        Returns:
            List of created node IDs
        """
        pass
    
    @abstractmethod
    async def batch_create_relationships(
        self,
        relationships: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Create multiple relationships in batch
        
        Args:
            relationships: List of relationship specifications
            
        Returns:
            List of created relationship IDs
        """
        pass
    
    # Metadata and Statistics
    
    @abstractmethod
    async def get_node_count(
        self,
        labels: Optional[List[str]] = None
    ) -> int:
        """Get count of nodes, optionally filtered by labels"""
        pass
    
    @abstractmethod
    async def get_relationship_count(
        self,
        rel_types: Optional[List[str]] = None
    ) -> int:
        """Get count of relationships, optionally filtered by type"""
        pass
    
    @abstractmethod
    async def get_labels(self) -> List[str]:
        """Get all node labels in the database"""
        pass
    
    @abstractmethod
    async def get_relationship_types(self) -> List[str]:
        """Get all relationship types in the database"""
        pass
    
    @abstractmethod
    async def get_schema(self) -> Dict[str, Any]:
        """Get graph schema information"""
        pass
    
    # Indexing
    
    @abstractmethod
    async def create_index(
        self,
        label: str,
        property: str
    ) -> bool:
        """
        Create index on node property
        
        Args:
            label: Node label
            property: Property name
            
        Returns:
            Success status
        """
        pass
    
    @abstractmethod
    async def list_indexes(self) -> List[Dict[str, Any]]:
        """List all indexes in the database"""
        pass
    
    # Transaction Support
    
    @abstractmethod
    async def begin_transaction(self) -> Any:
        """Begin a new transaction"""
        pass
    
    @abstractmethod
    async def commit_transaction(self, transaction: Any) -> bool:
        """Commit a transaction"""
        pass
    
    @abstractmethod
    async def rollback_transaction(self, transaction: Any) -> bool:
        """Rollback a transaction"""
        pass
