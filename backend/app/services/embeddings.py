"""
Embedding service for vector generation and similarity search
"""
import logging
from typing import List, Dict, Any, Optional
import openai
from sentence_transformers import SentenceTransformer
import numpy as np
from app.utils.config import settings

logger = logging.getLogger(__name__)

class EmbeddingService:
    """Service for generating and managing embeddings"""
    
    def __init__(self):
        self.model_name = getattr(settings, 'OPENAI_EMBEDDING_MODEL', 'text-embedding-3-large')
        self.sentence_transformer = None
        self.dimension = 1536  # Default for OpenAI embeddings
        
    async def initialize(self):
        """Initialize the embedding service"""
        try:
            # Initialize OpenAI client
            if hasattr(settings, 'OPENAI_API_KEY') and settings.OPENAI_API_KEY:
                openai.api_key = settings.OPENAI_API_KEY
                logger.info(f"OpenAI embedding service initialized with model: {self.model_name}")
            else:
                logger.warning("OpenAI API key not found, falling back to local embeddings")
                # Initialize local sentence transformer as fallback
                self.sentence_transformer = SentenceTransformer('all-MiniLM-L6-v2')
                self.dimension = 384  # Dimension for MiniLM model
                logger.info("Local sentence transformer initialized")
                
        except Exception as e:
            logger.error(f"Failed to initialize embedding service: {e}")
            raise
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for a single text"""
        try:
            if hasattr(settings, 'OPENAI_API_KEY') and settings.OPENAI_API_KEY:
                return await self._openai_embedding(text)
            else:
                return self._local_embedding(text)
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            raise
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        try:
            if hasattr(settings, 'OPENAI_API_KEY') and settings.OPENAI_API_KEY:
                return await self._openai_embeddings(texts)
            else:
                return self._local_embeddings(texts)
        except Exception as e:
            logger.error(f"Failed to generate embeddings: {e}")
            raise
    
    async def _openai_embedding(self, text: str) -> List[float]:
        """Generate embedding using OpenAI API"""
        try:
            response = await openai.Embedding.acreate(
                model=self.model_name,
                input=text
            )
            return response['data'][0]['embedding']
        except Exception as e:
            logger.error(f"OpenAI embedding failed: {e}")
            # Fallback to local embeddings
            return self._local_embedding(text)
    
    async def _openai_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using OpenAI API for multiple texts"""
        try:
            response = await openai.Embedding.acreate(
                model=self.model_name,
                input=texts
            )
            return [item['embedding'] for item in response['data']]
        except Exception as e:
            logger.error(f"OpenAI embeddings failed: {e}")
            # Fallback to local embeddings
            return self._local_embeddings(texts)
    
    def _local_embedding(self, text: str) -> List[float]:
        """Generate embedding using local sentence transformer"""
        if self.sentence_transformer is None:
            self.sentence_transformer = SentenceTransformer('all-MiniLM-L6-v2')
        
        embedding = self.sentence_transformer.encode(text)
        return embedding.tolist()
    
    def _local_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using local sentence transformer for multiple texts"""
        if self.sentence_transformer is None:
            self.sentence_transformer = SentenceTransformer('all-MiniLM-L6-v2')
        
        embeddings = self.sentence_transformer.encode(texts)
        return embeddings.tolist()
    
    def cosine_similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
        """Calculate cosine similarity between two embeddings"""
        try:
            vec1 = np.array(embedding1)
            vec2 = np.array(embedding2)
            
            dot_product = np.dot(vec1, vec2)
            norm1 = np.linalg.norm(vec1)
            norm2 = np.linalg.norm(vec2)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            return float(dot_product / (norm1 * norm2))
        except Exception as e:
            logger.error(f"Failed to calculate cosine similarity: {e}")
            return 0.0
    
    def get_dimension(self) -> int:
        """Get the dimension of embeddings"""
        return self.dimension

# Global embedding service instance
embedding_service = EmbeddingService()

async def get_embedding_service() -> EmbeddingService:
    """FastAPI dependency for embedding service"""
    return embedding_service