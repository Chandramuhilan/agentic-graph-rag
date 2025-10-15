import asyncio
import logging
from typing import List, Dict, Any, Optional, Union
import hashlib
from datetime import datetime

import openai
import numpy as np
from sentence_transformers import SentenceTransformer

from app.utils.config import settings
from vector_index.pinecone_client import pinecone_client

logger = logging.getLogger(__name__)

class EmbeddingService:
    """
    Service for generating and managing embeddings.
    
    Supports multiple embedding models:
    - OpenAI text-embedding-3-large
    - Sentence Transformers models
    - Custom embedding models
    """
    
    def __init__(self):
        self.openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.sentence_transformer = None
        self.embedding_model = settings.EMBEDDING_MODEL
        
        # Initialize sentence transformer for backup/alternative embeddings
        try:
            self.sentence_transformer = SentenceTransformer('all-mpnet-base-v2')
        except Exception as e:
            logger.warning(f"Could not load sentence transformer: {str(e)}")
    
    async def generate_embedding(
        self, 
        text: str, 
        model: Optional[str] = None
    ) -> List[float]:
        """
        Generate embedding for text using specified model.
        
        Args:
            text: Text to embed
            model: Embedding model to use (defaults to configured model)
        """
        model = model or self.embedding_model
        
        try:
            if model.startswith('text-embedding'):
                # Use OpenAI embeddings
                return await self._generate_openai_embedding(text, model)
            else:
                # Use sentence transformer
                return await self._generate_sentence_transformer_embedding(text, model)
                
        except Exception as e:
            logger.error(f"Error generating embedding: {str(e)}")
            raise
    
    async def _generate_openai_embedding(self, text: str, model: str) -> List[float]:
        """Generate embedding using OpenAI API"""
        try:
            response = await self.openai_client.embeddings.create(
                model=model,
                input=text.replace("\n", " "),
                encoding_format="float"
            )
            
            embedding = response.data[0].embedding
            logger.debug(f"Generated OpenAI embedding of dimension {len(embedding)}")
            
            return embedding
            
        except Exception as e:
            logger.error(f"Error with OpenAI embedding: {str(e)}")
            raise
    
    async def _generate_sentence_transformer_embedding(
        self, 
        text: str, 
        model: str
    ) -> List[float]:
        """Generate embedding using sentence transformer"""
        try:
            if not self.sentence_transformer:
                raise ValueError("Sentence transformer not available")
            
            # Run in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            embedding = await loop.run_in_executor(
                None, 
                self.sentence_transformer.encode, 
                text
            )
            
            # Convert to list and normalize
            embedding_list = embedding.tolist()
            
            # Normalize to unit vector
            norm = np.linalg.norm(embedding_list)
            if norm > 0:
                embedding_list = (embedding / norm).tolist()
            
            logger.debug(f"Generated sentence transformer embedding of dimension {len(embedding_list)}")
            
            return embedding_list
            
        except Exception as e:
            logger.error(f"Error with sentence transformer embedding: {str(e)}")
            raise
    
    async def generate_batch_embeddings(
        self, 
        texts: List[str], 
        model: Optional[str] = None,
        batch_size: int = 100
    ) -> List[List[float]]:
        """
        Generate embeddings for multiple texts efficiently.
        
        Args:
            texts: List of texts to embed
            model: Embedding model to use
            batch_size: Batch size for processing
        """
        model = model or self.embedding_model
        embeddings = []
        
        try:
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                
                if model.startswith('text-embedding'):
                    batch_embeddings = await self._generate_openai_batch_embeddings(batch, model)
                else:
                    batch_embeddings = await self._generate_sentence_transformer_batch_embeddings(batch, model)
                
                embeddings.extend(batch_embeddings)
                
                logger.debug(f"Generated embeddings for batch {i//batch_size + 1}")
            
            logger.info(f"Generated {len(embeddings)} embeddings total")
            return embeddings
            
        except Exception as e:
            logger.error(f"Error generating batch embeddings: {str(e)}")
            raise
    
    async def _generate_openai_batch_embeddings(
        self, 
        texts: List[str], 
        model: str
    ) -> List[List[float]]:
        """Generate batch embeddings using OpenAI API"""
        try:
            # Clean texts
            cleaned_texts = [text.replace("\n", " ") for text in texts]
            
            response = await self.openai_client.embeddings.create(
                model=model,
                input=cleaned_texts,
                encoding_format="float"
            )
            
            embeddings = [data.embedding for data in response.data]
            return embeddings
            
        except Exception as e:
            logger.error(f"Error with OpenAI batch embeddings: {str(e)}")
            raise
    
    async def _generate_sentence_transformer_batch_embeddings(
        self, 
        texts: List[str], 
        model: str
    ) -> List[List[float]]:
        """Generate batch embeddings using sentence transformer"""
        try:
            if not self.sentence_transformer:
                raise ValueError("Sentence transformer not available")
            
            # Run in thread pool
            loop = asyncio.get_event_loop()
            embeddings = await loop.run_in_executor(
                None, 
                self.sentence_transformer.encode, 
                texts
            )
            
            # Normalize embeddings
            normalized_embeddings = []
            for embedding in embeddings:
                norm = np.linalg.norm(embedding)
                if norm > 0:
                    normalized_embeddings.append((embedding / norm).tolist())
                else:
                    normalized_embeddings.append(embedding.tolist())
            
            return normalized_embeddings
            
        except Exception as e:
            logger.error(f"Error with sentence transformer batch embeddings: {str(e)}")
            raise
    
    async def store_chunk_embeddings(
        self, 
        document_id: str,
        chunk_embeddings: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Store chunk embeddings in vector database.
        
        Args:
            document_id: Document identifier
            chunk_embeddings: List of chunk data with embeddings
        """
        try:
            vectors = []
            
            for chunk_data in chunk_embeddings:
                chunk_id = f"chunk_{document_id}_{chunk_data['index']}"
                
                vector = {
                    'id': chunk_id,
                    'values': chunk_data['embedding'],
                    'metadata': {
                        'type': 'chunk',
                        'document_id': document_id,
                        'chunk_index': chunk_data['index'],
                        'content': chunk_data['content'][:500],  # Truncate for metadata
                        'char_start': chunk_data.get('start_char', 0),
                        'char_end': chunk_data.get('end_char', 0),
                        'created_at': datetime.utcnow().isoformat()
                    }
                }
                vectors.append(vector)
            
            # Store in Pinecone
            namespace = f"user_{document_id.split('_')[0]}"  # Extract user ID for namespace
            result = await pinecone_client.upsert_vectors(vectors, namespace=namespace)
            
            logger.info(f"Stored {len(vectors)} chunk embeddings for document {document_id}")
            return result
            
        except Exception as e:
            logger.error(f"Error storing chunk embeddings: {str(e)}")
            raise
    
    async def store_entity_embeddings(
        self, 
        document_id: str,
        entity_embeddings: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Store entity embeddings in vector database.
        
        Args:
            document_id: Document identifier
            entity_embeddings: List of entity data with embeddings
        """
        try:
            vectors = []
            
            for entity_data in entity_embeddings:
                entity_id = f"entity_{hashlib.md5(entity_data['name'].encode()).hexdigest()}"
                
                vector = {
                    'id': entity_id,
                    'values': entity_data['embedding'],
                    'metadata': {
                        'type': 'entity',
                        'entity_name': entity_data['name'],
                        'entity_type': entity_data['type'],
                        'document_id': document_id,
                        'created_at': datetime.utcnow().isoformat()
                    }
                }
                vectors.append(vector)
            
            # Store in Pinecone
            namespace = f"user_{document_id.split('_')[0]}"  # Extract user ID for namespace
            result = await pinecone_client.upsert_vectors(vectors, namespace=namespace)
            
            logger.info(f"Stored {len(vectors)} entity embeddings for document {document_id}")
            return result
            
        except Exception as e:
            logger.error(f"Error storing entity embeddings: {str(e)}")
            raise
    
    async def semantic_search(
        self,
        query: str,
        user_id: str,
        search_type: str = "both",  # "chunks", "entities", "both"
        top_k: int = 10,
        document_ids: Optional[List[str]] = None,
        entity_types: Optional[List[str]] = None
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Perform semantic search across chunks and/or entities.
        
        Args:
            query: Search query
            user_id: User identifier for namespace
            search_type: Type of search ("chunks", "entities", "both")
            top_k: Number of results per type
            document_ids: Filter by specific documents
            entity_types: Filter by specific entity types
        """
        try:
            # Generate query embedding
            query_embedding = await self.generate_embedding(query)
            
            results = {}
            namespace = f"user_{user_id}"
            
            if search_type in ["chunks", "both"]:
                # Search chunks
                chunk_filter = {"type": "chunks"}
                if document_ids:
                    chunk_filter["document_id"] = {"$in": document_ids}
                
                chunk_results = await pinecone_client.query_vectors(
                    query_vector=query_embedding,
                    top_k=top_k,
                    namespace=namespace,
                    filter_metadata=chunk_filter,
                    include_metadata=True
                )
                results["chunks"] = chunk_results
            
            if search_type in ["entities", "both"]:
                # Search entities
                entity_filter = {"type": "entity"}
                if document_ids:
                    entity_filter["document_id"] = {"$in": document_ids}
                if entity_types:
                    entity_filter["entity_type"] = {"$in": entity_types}
                
                entity_results = await pinecone_client.query_vectors(
                    query_vector=query_embedding,
                    top_k=top_k,
                    namespace=namespace,
                    filter_metadata=entity_filter,
                    include_metadata=True
                )
                results["entities"] = entity_results
            
            logger.info(f"Semantic search returned {len(results)} result sets")
            return results
            
        except Exception as e:
            logger.error(f"Error in semantic search: {str(e)}")
            raise
    
    async def find_similar_entities(
        self,
        entity_name: str,
        user_id: str,
        top_k: int = 5,
        threshold: float = 0.8
    ) -> List[Dict[str, Any]]:
        """Find entities similar to the given entity"""
        try:
            # Generate embedding for entity
            entity_embedding = await self.generate_embedding(entity_name)
            
            # Search for similar entities
            namespace = f"user_{user_id}"
            entity_filter = {"type": "entity"}
            
            results = await pinecone_client.query_vectors(
                query_vector=entity_embedding,
                top_k=top_k + 1,  # +1 to exclude self if present
                namespace=namespace,
                filter_metadata=entity_filter,
                include_metadata=True
            )
            
            # Filter by threshold and exclude self
            similar_entities = []
            for result in results:
                if (result['score'] >= threshold and 
                    result['metadata'].get('entity_name') != entity_name):
                    similar_entities.append(result)
            
            return similar_entities[:top_k]
            
        except Exception as e:
            logger.error(f"Error finding similar entities: {str(e)}")
            raise
    
    async def delete_document_embeddings(
        self, 
        document_id: str, 
        user_id: str
    ) -> Dict[str, Any]:
        """Delete all embeddings for a document"""
        try:
            namespace = f"user_{user_id}"
            
            # Get all vector IDs for the document
            # This is a simplified approach - in production, you might want to maintain
            # a mapping of document_id to vector IDs
            chunk_filter = {"document_id": document_id}
            
            # Query to get all vectors for the document
            chunk_results = await pinecone_client.query_vectors(
                query_vector=[0.0] * settings.VECTOR_DIMENSION,  # Dummy vector
                top_k=10000,  # Large number to get all
                namespace=namespace,
                filter_metadata=chunk_filter,
                include_metadata=False
            )
            
            if chunk_results:
                vector_ids = [result['id'] for result in chunk_results]
                delete_result = await pinecone_client.delete_vectors(vector_ids, namespace=namespace)
                
                logger.info(f"Deleted embeddings for document {document_id}")
                return delete_result
            
            return {"deleted_count": 0, "message": "No embeddings found for document"}
            
        except Exception as e:
            logger.error(f"Error deleting document embeddings: {str(e)}")
            raise

# Global service instance
embedding_service = EmbeddingService()