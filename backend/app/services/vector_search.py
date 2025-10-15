"""
Vector Search Service - Pinecone integration for semantic search.

Provides vector-based search, embedding management, and similarity matching.
"""

import logging
from typing import List, Optional, Dict, Any
import asyncio
from datetime import datetime

from app.utils.config import settings
from vector_index.pinecone_client import PineconeClient
from vector_index.embedding_utils import EmbeddingUtils

logger = logging.getLogger(__name__)

class VectorSearchService:
    """Service for vector-based semantic search using Pinecone"""
    
    def __init__(self):
        self.pinecone_client = PineconeClient()
        self.embedding_utils = EmbeddingUtils()
        self._initialized = False
    
    async def initialize(self):
        """Initialize the vector search service"""
        if not self._initialized:
            await self.pinecone_client.initialize()
            await self.embedding_utils.initialize()
            self._initialized = True
    
    async def search(
        self,
        query: str,
        filters: Dict[str, Any],
        top_k: int = 10,
        include_metadata: bool = True
    ) -> List[Dict[str, Any]]:
        """Search vectors using semantic similarity"""
        
        try:
            # Ensure service is initialized
            if not self._initialized:
                await self.initialize()
            
            # Generate query embedding
            query_embedding = await self.embedding_utils.get_embedding(query)
            
            # Build filter conditions for Pinecone
            pinecone_filter = self._build_pinecone_filter(filters)
            
            # Execute search
            search_results = await self.pinecone_client.search(
                vector=query_embedding,
                top_k=top_k,
                filter=pinecone_filter,
                include_metadata=include_metadata
            )
            
            # Convert to standard format
            results = []
            for match in search_results.get("matches", []):
                result = {
                    "id": match["id"],
                    "type": "vector_match",
                    "content": match.get("metadata", {}).get("text", ""),
                    "text": match.get("metadata", {}).get("text", ""),
                    "metadata": match.get("metadata", {}),
                    "score": match["score"],
                    "confidence": min(match["score"] * 1.2, 1.0)  # Scale score to confidence
                }
                
                # Add source information
                result["metadata"]["source"] = "vector_search"
                result["metadata"]["embedding_model"] = settings.EMBEDDING_MODEL
                
                results.append(result)
            
            return results
        
        except Exception as e:
            logger.error(f"Error in vector search: {e}")
            return []
    
    async def hybrid_search(
        self,
        query: str,
        filters: Dict[str, Any],
        top_k: int = 10,
        alpha: float = 0.5  # Balance between vector and keyword search
    ) -> List[Dict[str, Any]]:
        """Perform hybrid search combining vector and keyword matching"""
        
        try:
            # Get vector search results
            vector_results = await self.search(query, filters, top_k * 2)
            
            # Get keyword search results
            keyword_results = await self._keyword_search(query, filters, top_k)
            
            # Combine and rerank results
            combined_results = self._combine_search_results(
                vector_results, keyword_results, alpha
            )
            
            return combined_results[:top_k]
        
        except Exception as e:
            logger.error(f"Error in hybrid search: {e}")
            return []
    
    async def _keyword_search(
        self,
        query: str,
        filters: Dict[str, Any],
        top_k: int
    ) -> List[Dict[str, Any]]:
        """Perform keyword-based search on vector metadata"""
        
        try:
            # Build keyword filter
            keyword_filter = self._build_pinecone_filter(filters)
            
            # Add text-based filtering (simplified implementation)
            query_terms = query.lower().split()
            
            # This is a simplified approach - in production, you might use
            # a proper keyword search engine like Elasticsearch
            all_results = await self.pinecone_client.search(
                vector=[0.0] * settings.VECTOR_DIMENSION,  # Dummy vector
                top_k=top_k * 10,  # Get more results to filter
                filter=keyword_filter,
                include_metadata=True
            )
            
            # Filter results based on keyword matching
            keyword_matches = []
            for match in all_results.get("matches", []):
                text = match.get("metadata", {}).get("text", "").lower()
                
                # Simple keyword matching
                match_score = 0
                for term in query_terms:
                    if term in text:
                        match_score += 1
                
                if match_score > 0:
                    match["score"] = match_score / len(query_terms)
                    keyword_matches.append(match)
            
            # Sort by keyword score and limit results
            keyword_matches.sort(key=lambda x: x["score"], reverse=True)
            
            # Convert to standard format
            results = []
            for match in keyword_matches[:top_k]:
                result = {
                    "id": match["id"],
                    "type": "keyword_match",
                    "content": match.get("metadata", {}).get("text", ""),
                    "text": match.get("metadata", {}).get("text", ""),
                    "metadata": match.get("metadata", {}),
                    "score": match["score"],
                    "confidence": min(match["score"] * 0.8, 1.0)
                }
                
                result["metadata"]["source"] = "keyword_search"
                results.append(result)
            
            return results
        
        except Exception as e:
            logger.error(f"Error in keyword search: {e}")
            return []
    
    def _combine_search_results(
        self,
        vector_results: List[Dict[str, Any]],
        keyword_results: List[Dict[str, Any]],
        alpha: float
    ) -> List[Dict[str, Any]]:
        """Combine vector and keyword search results using RRF (Reciprocal Rank Fusion)"""
        
        # Create unified result set
        all_results = {}
        
        # Add vector results with ranking
        for i, result in enumerate(vector_results):
            result_id = result["id"]
            vector_rank = i + 1
            
            if result_id not in all_results:
                all_results[result_id] = result.copy()
                all_results[result_id]["ranks"] = {}
            
            all_results[result_id]["ranks"]["vector"] = vector_rank
        
        # Add keyword results with ranking
        for i, result in enumerate(keyword_results):
            result_id = result["id"]
            keyword_rank = i + 1
            
            if result_id not in all_results:
                all_results[result_id] = result.copy()
                all_results[result_id]["ranks"] = {}
            
            all_results[result_id]["ranks"]["keyword"] = keyword_rank
        
        # Calculate combined scores using RRF
        k = 60  # RRF parameter
        for result_id, result in all_results.items():
            vector_rank = result["ranks"].get("vector", float('inf'))
            keyword_rank = result["ranks"].get("keyword", float('inf'))
            
            # RRF formula
            rrf_score = (alpha / (k + vector_rank)) + ((1 - alpha) / (k + keyword_rank))
            result["combined_score"] = rrf_score
            result["metadata"]["search_method"] = "hybrid"
        
        # Sort by combined score
        combined_results = list(all_results.values())
        combined_results.sort(key=lambda x: x["combined_score"], reverse=True)
        
        return combined_results
    
    def _build_pinecone_filter(self, filters: Dict[str, Any]) -> Dict[str, Any]:
        """Build Pinecone filter from general filters"""
        
        pinecone_filter = {}
        
        if "user_id" in filters:
            pinecone_filter["user_id"] = {"$eq": filters["user_id"]}
        
        if "ontology_id" in filters:
            pinecone_filter["ontology_id"] = {"$eq": filters["ontology_id"]}
        
        if "document_ids" in filters and filters["document_ids"]:
            pinecone_filter["document_id"] = {"$in": filters["document_ids"]}
        
        if "entity_types" in filters and filters["entity_types"]:
            pinecone_filter["entity_type"] = {"$in": filters["entity_types"]}
        
        return pinecone_filter
    
    async def add_document_chunks(
        self,
        document_id: str,
        chunks: List[Dict[str, Any]],
        user_id: str,
        ontology_id: Optional[str] = None
    ) -> bool:
        """Add document chunks to vector index"""
        
        try:
            # Ensure service is initialized
            if not self._initialized:
                await self.initialize()
            
            # Prepare vectors for upsert
            vectors = []
            
            for i, chunk in enumerate(chunks):
                # Generate embedding for chunk text
                text = chunk.get("text", "")
                if not text:
                    continue
                
                embedding = await self.embedding_utils.get_embedding(text)
                
                # Create vector record
                vector_id = f"{document_id}_chunk_{i}"
                metadata = {
                    "document_id": document_id,
                    "user_id": user_id,
                    "chunk_index": i,
                    "text": text,
                    "chunk_type": chunk.get("type", "text"),
                    "created_at": datetime.utcnow().isoformat()
                }
                
                if ontology_id:
                    metadata["ontology_id"] = ontology_id
                
                # Add any additional metadata from chunk
                for key, value in chunk.items():
                    if key not in ["text", "type"] and isinstance(value, (str, int, float, bool)):
                        metadata[f"chunk_{key}"] = value
                
                vectors.append({
                    "id": vector_id,
                    "values": embedding,
                    "metadata": metadata
                })
            
            # Upsert vectors to Pinecone
            if vectors:
                await self.pinecone_client.upsert(vectors)
                logger.info(f"Added {len(vectors)} chunks to vector index for document {document_id}")
                return True
            
            return False
        
        except Exception as e:
            logger.error(f"Error adding document chunks to vector index: {e}")
            return False
    
    async def delete_document_vectors(
        self,
        document_id: str,
        user_id: str
    ) -> bool:
        """Delete all vectors for a document"""
        
        try:
            # Ensure service is initialized
            if not self._initialized:
                await self.initialize()
            
            # Delete by filter
            delete_filter = {
                "document_id": {"$eq": document_id},
                "user_id": {"$eq": user_id}
            }
            
            await self.pinecone_client.delete(filter=delete_filter)
            logger.info(f"Deleted vectors for document {document_id}")
            return True
        
        except Exception as e:
            logger.error(f"Error deleting document vectors: {e}")
            return False
    
    async def get_similar_documents(
        self,
        document_id: str,
        user_id: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """Find documents similar to the given document"""
        
        try:
            # Get a representative chunk from the document
            search_filter = {
                "document_id": {"$eq": document_id},
                "user_id": {"$eq": user_id}
            }
            
            # Get first chunk as representative
            results = await self.pinecone_client.search(
                vector=[0.0] * settings.VECTOR_DIMENSION,  # Dummy vector
                top_k=1,
                filter=search_filter,
                include_metadata=True
            )
            
            if not results.get("matches"):
                return []
            
            # Use the first chunk's embedding to find similar documents
            representative_chunk = results["matches"][0]
            chunk_text = representative_chunk.get("metadata", {}).get("text", "")
            
            if not chunk_text:
                return []
            
            # Search for similar chunks from other documents
            query_embedding = await self.embedding_utils.get_embedding(chunk_text)
            
            similar_filter = {
                "user_id": {"$eq": user_id},
                "document_id": {"$ne": document_id}  # Exclude the source document
            }
            
            similar_results = await self.pinecone_client.search(
                vector=query_embedding,
                top_k=top_k * 3,  # Get more results to group by document
                filter=similar_filter,
                include_metadata=True
            )
            
            # Group results by document and get top document per group
            document_scores = {}
            for match in similar_results.get("matches", []):
                doc_id = match.get("metadata", {}).get("document_id")
                if doc_id and doc_id not in document_scores:
                    document_scores[doc_id] = {
                        "document_id": doc_id,
                        "score": match["score"],
                        "sample_text": match.get("metadata", {}).get("text", "")[:200]
                    }
            
            # Sort by score and return top_k
            similar_docs = list(document_scores.values())
            similar_docs.sort(key=lambda x: x["score"], reverse=True)
            
            return similar_docs[:top_k]
        
        except Exception as e:
            logger.error(f"Error finding similar documents: {e}")
            return []
    
    async def get_index_stats(self, user_id: str) -> Dict[str, Any]:
        """Get statistics about the vector index for a user"""
        
        try:
            # Ensure service is initialized
            if not self._initialized:
                await self.initialize()
            
            # Get index stats from Pinecone
            index_stats = await self.pinecone_client.describe_index_stats()
            
            # Get user-specific stats
            user_filter = {"user_id": {"$eq": user_id}}
            
            # Count user's vectors (this is a simplified approach)
            # In production, you might maintain separate counters
            user_vectors = await self.pinecone_client.search(
                vector=[0.0] * settings.VECTOR_DIMENSION,
                top_k=10000,  # Max limit to get count
                filter=user_filter,
                include_metadata=False
            )
            
            user_vector_count = len(user_vectors.get("matches", []))
            
            return {
                "total_vectors": index_stats.get("total_vector_count", 0),
                "user_vectors": user_vector_count,
                "dimension": settings.VECTOR_DIMENSION,
                "index_fullness": index_stats.get("index_fullness", 0.0),
                "namespaces": list(index_stats.get("namespaces", {}).keys())
            }
        
        except Exception as e:
            logger.error(f"Error getting index stats: {e}")
            return {
                "total_vectors": 0,
                "user_vectors": 0,
                "dimension": settings.VECTOR_DIMENSION,
                "index_fullness": 0.0,
                "namespaces": []
            }