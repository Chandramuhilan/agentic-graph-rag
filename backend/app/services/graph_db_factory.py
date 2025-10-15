"""
Graph Database Factory
Provides unified interface to Neo4j or Neptune based on configuration
"""
import logging
from app.services.graph_db_interface import GraphDatabaseInterface
from app.services.neo4j_adapter import Neo4jAdapter
from app.services.neptune_adapter import NeptuneAdapter
from app.utils.config import settings

logger = logging.getLogger(__name__)


class GraphDatabaseFactory:
    """Factory for creating graph database instances"""
    
    _instance: GraphDatabaseInterface = None
    
    @classmethod
    async def get_instance(cls) -> GraphDatabaseInterface:
        """
        Get or create graph database instance based on configuration
        
        Returns:
            GraphDatabaseInterface: Connected graph database instance
        """
        if cls._instance is None:
            cls._instance = await cls.create()
        
        return cls._instance
    
    @classmethod
    async def create(cls) -> GraphDatabaseInterface:
        """
        Create and connect to graph database
        
        Returns:
            GraphDatabaseInterface: Connected graph database instance
            
        Raises:
            ValueError: If graph database type is not supported
        """
        db_type = settings.GRAPH_DB_TYPE.lower()
        
        logger.info(f"Creating graph database connection: {db_type}")
        
        if db_type == "neo4j":
            adapter = Neo4jAdapter()
        elif db_type == "neptune":
            adapter = NeptuneAdapter()
        else:
            raise ValueError(
                f"Unsupported graph database type: {db_type}. "
                "Supported types: 'neo4j', 'neptune'"
            )
        
        # Connect to the database
        await adapter.connect()
        
        # Verify connection
        if not await adapter.health_check():
            raise ConnectionError(f"Failed to connect to {db_type}")
        
        logger.info(f"Successfully connected to {db_type}")
        
        return adapter
    
    @classmethod
    async def close(cls):
        """Close existing graph database connection"""
        if cls._instance:
            await cls._instance.disconnect()
            cls._instance = None
            logger.info("Closed graph database connection")
    
    @classmethod
    async def reset(cls):
        """Reset and recreate graph database connection"""
        await cls.close()
        cls._instance = await cls.create()
        return cls._instance


# Convenience function for dependency injection
async def get_graph_db() -> GraphDatabaseInterface:
    """
    Dependency function for FastAPI routes
    
    Usage:
        @router.get("/nodes")
        async def get_nodes(graph_db: GraphDatabaseInterface = Depends(get_graph_db)):
            nodes = await graph_db.find_nodes(labels=["Document"])
            return nodes
    """
    return await GraphDatabaseFactory.get_instance()


# Startup and shutdown handlers
async def init_graph_db():
    """Initialize graph database on application startup"""
    try:
        db = await GraphDatabaseFactory.get_instance()
        logger.info(f"Graph database initialized: {db.get_query_language().value}")
    except Exception as e:
        logger.error(f"Failed to initialize graph database: {e}")
        raise


async def close_graph_db():
    """Close graph database on application shutdown"""
    try:
        await GraphDatabaseFactory.close()
        logger.info("Graph database closed")
    except Exception as e:
        logger.error(f"Error closing graph database: {e}")
