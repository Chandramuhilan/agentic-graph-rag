import asyncio
import logging
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from datetime import datetime

import pinecone
import openai
from pinecone import Pinecone

from app.utils.config import settings

logger = logging.getLogger(__name__)

class PineconeClient:
    """
    Pinecone vector database client for managing embeddings.
    
    Handles:
    - Index management and initialization
    - Embedding storage and retrieval
    - Semantic search operations
    - Metadata filtering
    """
    
    def __init__(self):
        self.pc = Pinecone(api_key=settings.PINECONE_API_KEY)
        self.index_name = settings.PINECONE_INDEX_NAME
        self.dimension = settings.VECTOR_DIMENSION
        self.index = None
        
    async def initialize(self):
        """Initialize Pinecone index"""
        try:
            # Check if index exists
            existing_indexes = self.pc.list_indexes()
            
            if self.index_name not in [idx['name'] for idx in existing_indexes]:
                # Create index if it doesn't exist
                self.pc.create_index(
                    name=self.index_name,
                    dimension=self.dimension,
                    metric='cosine',
                    spec=pinecone.ServerlessSpec(
                        cloud='aws',
                        region='us-west-2'  # Adjust based on your needs
                    )
                )
                logger.info(f"Created Pinecone index: {self.index_name}")
            
            # Connect to index
            self.index = self.pc.Index(self.index_name)
            logger.info(f"Connected to Pinecone index: {self.index_name}")
            
        except Exception as e:
            logger.error(f"Error initializing Pinecone: {str(e)}")
            raise
    
    async def upsert_vectors(
        self, 
        vectors: List[Dict[str, Any]], 
        namespace: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Upload vectors to Pinecone index.
        
        Args:
            vectors: List of vector dictionaries with id, values, and metadata
            namespace: Optional namespace for organizing vectors
        """
        try:
            if not self.index:
                await self.initialize()
            
            # Format vectors for Pinecone
            formatted_vectors = []
            for vector in vectors:
                formatted_vectors.append({
                    'id': vector['id'],
                    'values': vector['values'],
                    'metadata': vector.get('metadata', {})
                })
            
            # Upsert in batches to avoid rate limits
            batch_size = 100
            upserted_count = 0
            
            for i in range(0, len(formatted_vectors), batch_size):
                batch = formatted_vectors[i:i + batch_size]
                
                result = self.index.upsert(
                    vectors=batch,
                    namespace=namespace
                )
                
                upserted_count += result.upserted_count
                logger.debug(f"Upserted batch {i//batch_size + 1}: {result.upserted_count} vectors")
            
            logger.info(f"Successfully upserted {upserted_count} vectors to Pinecone")
            
            return {
                "upserted_count": upserted_count,
                "namespace": namespace,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error upserting vectors: {str(e)}")
            raise
    
    async def query_vectors(
        self,
        query_vector: List[float],
        top_k: int = 10,
        namespace: Optional[str] = None,
        filter_metadata: Optional[Dict[str, Any]] = None,
        include_metadata: bool = True,
        include_values: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Query vectors for similarity search.
        
        Args:
            query_vector: Query embedding vector
            top_k: Number of results to return
            namespace: Namespace to search in
            filter_metadata: Metadata filters
            include_metadata: Whether to include metadata in results
            include_values: Whether to include vector values in results
        """
        try:
            if not self.index:
                await self.initialize()
            
            # Execute query
            result = self.index.query(
                vector=query_vector,
                top_k=top_k,
                namespace=namespace,
                filter=filter_metadata,
                include_metadata=include_metadata,
                include_values=include_values
            )
            
            # Format results
            matches = []
            for match in result.matches:
                match_data = {
                    'id': match.id,
                    'score': match.score,
                }
                
                if include_metadata and hasattr(match, 'metadata'):
                    match_data['metadata'] = match.metadata
                
                if include_values and hasattr(match, 'values'):
                    match_data['values'] = match.values
                
                matches.append(match_data)
            
            logger.debug(f"Retrieved {len(matches)} matches from Pinecone")
            return matches
            
        except Exception as e:
            logger.error(f"Error querying vectors: {str(e)}")
            raise
    
    async def delete_vectors(
        self,
        ids: List[str],
        namespace: Optional[str] = None
    ) -> Dict[str, Any]:
        """Delete vectors by IDs"""
        try:
            if not self.index:
                await self.initialize()
            
            # Delete in batches
            batch_size = 1000
            deleted_count = 0
            
            for i in range(0, len(ids), batch_size):
                batch_ids = ids[i:i + batch_size]
                
                self.index.delete(
                    ids=batch_ids,
                    namespace=namespace
                )
                
                deleted_count += len(batch_ids)
                logger.debug(f"Deleted batch {i//batch_size + 1}: {len(batch_ids)} vectors")
            
            logger.info(f"Successfully deleted {deleted_count} vectors from Pinecone")
            
            return {
                "deleted_count": deleted_count,
                "namespace": namespace,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error deleting vectors: {str(e)}")
            raise
    
    async def get_index_stats(self, namespace: Optional[str] = None) -> Dict[str, Any]:
        """Get index statistics"""
        try:
            if not self.index:
                await self.initialize()
            
            stats = self.index.describe_index_stats()
            
            return {
                "total_vectors": stats.total_vector_count,
                "dimension": stats.dimension,
                "index_fullness": stats.index_fullness,
                "namespaces": stats.namespaces,
                "namespace": namespace
            }
            
        except Exception as e:
            logger.error(f"Error getting index stats: {str(e)}")
            raise

# Global client instance
pinecone_client = PineconeClient()