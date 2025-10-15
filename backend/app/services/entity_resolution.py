"""
Entity Resolution and Deduplication Service
Handles fuzzy matching and merging of duplicate entities in knowledge graph
"""
import logging
from typing import List, Dict, Any, Optional, Tuple
from difflib import SequenceMatcher
import re
from app.services.embeddings import get_embedding_service
from app.utils.config import settings

logger = logging.getLogger(__name__)


class EntityResolutionService:
    """
    Service for identifying and resolving duplicate entities
    Uses multiple strategies: name matching, embedding similarity, attribute comparison
    """
    
    def __init__(self):
        self.embedding_service = get_embedding_service()
        self.name_similarity_threshold = 0.85
        self.embedding_similarity_threshold = 0.90
        self.combined_threshold = 0.80
        
    def normalize_entity_name(self, name: str) -> str:
        """
        Normalize entity name for comparison
        
        Args:
            name: Raw entity name
            
        Returns:
            Normalized name (lowercase, no extra spaces, etc.)
        """
        # Convert to lowercase
        name = name.lower()
        
        # Remove extra whitespace
        name = " ".join(name.split())
        
        # Remove common prefixes/suffixes
        prefixes = ["the ", "a ", "an "]
        for prefix in prefixes:
            if name.startswith(prefix):
                name = name[len(prefix):]
        
        # Remove punctuation at end
        name = name.rstrip('.,!?;:')
        
        return name.strip()
    
    def calculate_name_similarity(self, name1: str, name2: str) -> float:
        """
        Calculate similarity between two entity names using string matching
        
        Args:
            name1: First entity name
            name2: Second entity name
            
        Returns:
            Similarity score between 0 and 1
        """
        # Normalize names
        n1 = self.normalize_entity_name(name1)
        n2 = self.normalize_entity_name(name2)
        
        # Exact match after normalization
        if n1 == n2:
            return 1.0
        
        # Use SequenceMatcher for fuzzy matching
        similarity = SequenceMatcher(None, n1, n2).ratio()
        
        # Bonus for substring matches
        if n1 in n2 or n2 in n1:
            similarity = max(similarity, 0.85)
        
        # Check for acronym matches (e.g., "USA" vs "United States of America")
        if self._is_acronym_match(n1, n2):
            similarity = max(similarity, 0.90)
        
        return similarity
    
    def _is_acronym_match(self, name1: str, name2: str) -> bool:
        """Check if one name is an acronym of the other"""
        # Extract first letters
        words1 = name1.split()
        words2 = name2.split()
        
        if len(words1) == 1 and len(words2) > 1:
            acronym = ''.join([w[0] for w in words2 if w])
            return name1.replace('.', '').replace(' ', '').lower() == acronym.lower()
        
        if len(words2) == 1 and len(words1) > 1:
            acronym = ''.join([w[0] for w in words1 if w])
            return name2.replace('.', '').replace(' ', '').lower() == acronym.lower()
        
        return False
    
    async def calculate_semantic_similarity(
        self,
        entity1: Dict[str, Any],
        entity2: Dict[str, Any]
    ) -> float:
        """
        Calculate semantic similarity using embeddings
        
        Args:
            entity1: First entity with name, type, and optional embedding
            entity2: Second entity
            
        Returns:
            Similarity score between 0 and 1
        """
        try:
            # Get or generate embeddings
            emb1 = entity1.get('embedding')
            if not emb1:
                emb1 = await self.embedding_service.embed_entity(
                    entity1['name'],
                    entity1.get('type', ''),
                    entity1.get('description', '')
                )
            
            emb2 = entity2.get('embedding')
            if not emb2:
                emb2 = await self.embedding_service.embed_entity(
                    entity2['name'],
                    entity2.get('type', ''),
                    entity2.get('description', '')
                )
            
            # Calculate cosine similarity
            similarity = self.embedding_service.cosine_similarity(emb1, emb2)
            
            # Normalize to 0-1 range (cosine similarity can be -1 to 1)
            return (similarity + 1) / 2
            
        except Exception as e:
            logger.error(f"Error calculating semantic similarity: {e}")
            return 0.0
    
    def calculate_attribute_similarity(
        self,
        entity1: Dict[str, Any],
        entity2: Dict[str, Any]
    ) -> float:
        """
        Calculate similarity based on shared attributes
        
        Args:
            entity1: First entity with attributes
            entity2: Second entity
            
        Returns:
            Similarity score between 0 and 1
        """
        attrs1 = entity1.get('attributes', {})
        attrs2 = entity2.get('attributes', {})
        
        if not attrs1 and not attrs2:
            return 0.5  # Neutral if no attributes
        
        if not attrs1 or not attrs2:
            return 0.3  # Low similarity if one has no attributes
        
        # Find common attribute keys
        common_keys = set(attrs1.keys()) & set(attrs2.keys())
        
        if not common_keys:
            return 0.2  # Very low if no common attributes
        
        # Calculate match ratio for common attributes
        matches = 0
        for key in common_keys:
            val1 = str(attrs1[key]).lower()
            val2 = str(attrs2[key]).lower()
            
            if val1 == val2:
                matches += 1
            elif val1 in val2 or val2 in val1:
                matches += 0.7
        
        similarity = matches / len(common_keys)
        return min(similarity, 1.0)
    
    async def calculate_combined_similarity(
        self,
        entity1: Dict[str, Any],
        entity2: Dict[str, Any],
        weights: Optional[Dict[str, float]] = None
    ) -> Dict[str, float]:
        """
        Calculate combined similarity score using multiple strategies
        
        Args:
            entity1: First entity
            entity2: Second entity
            weights: Optional custom weights for each strategy
            
        Returns:
            Dictionary with individual scores and combined score
        """
        if weights is None:
            weights = {
                'name': 0.35,
                'semantic': 0.45,
                'attributes': 0.20
            }
        
        # Calculate individual scores
        name_score = self.calculate_name_similarity(
            entity1['name'],
            entity2['name']
        )
        
        semantic_score = await self.calculate_semantic_similarity(
            entity1,
            entity2
        )
        
        attribute_score = self.calculate_attribute_similarity(
            entity1,
            entity2
        )
        
        # Combined weighted score
        combined = (
            weights['name'] * name_score +
            weights['semantic'] * semantic_score +
            weights['attributes'] * attribute_score
        )
        
        return {
            'name_similarity': name_score,
            'semantic_similarity': semantic_score,
            'attribute_similarity': attribute_score,
            'combined_score': combined,
            'is_duplicate': combined >= self.combined_threshold
        }
    
    async def find_duplicates(
        self,
        entities: List[Dict[str, Any]],
        similarity_threshold: Optional[float] = None
    ) -> List[Tuple[Dict[str, Any], Dict[str, Any], float]]:
        """
        Find all duplicate entity pairs in a list
        
        Args:
            entities: List of entities to check
            similarity_threshold: Optional custom threshold
            
        Returns:
            List of (entity1, entity2, similarity_score) tuples
        """
        threshold = similarity_threshold or self.combined_threshold
        duplicates = []
        
        # Compare each pair
        for i in range(len(entities)):
            for j in range(i + 1, len(entities)):
                entity1 = entities[i]
                entity2 = entities[j]
                
                # Quick filter: check name similarity first
                name_sim = self.calculate_name_similarity(
                    entity1['name'],
                    entity2['name']
                )
                
                if name_sim < 0.70:
                    continue  # Skip if names are too different
                
                # Full similarity check
                scores = await self.calculate_combined_similarity(
                    entity1,
                    entity2
                )
                
                if scores['combined_score'] >= threshold:
                    duplicates.append((
                        entity1,
                        entity2,
                        scores['combined_score']
                    ))
        
        # Sort by similarity score (highest first)
        duplicates.sort(key=lambda x: x[2], reverse=True)
        
        return duplicates
    
    def merge_entities(
        self,
        entity1: Dict[str, Any],
        entity2: Dict[str, Any],
        prefer_entity1: bool = True
    ) -> Dict[str, Any]:
        """
        Merge two duplicate entities into one
        
        Args:
            entity1: First entity (preferred by default)
            entity2: Second entity
            prefer_entity1: If True, prefer entity1's values on conflicts
            
        Returns:
            Merged entity dictionary
        """
        primary = entity1 if prefer_entity1 else entity2
        secondary = entity2 if prefer_entity1 else entity1
        
        merged = {
            'id': primary.get('id'),
            'name': primary['name'],
            'type': primary.get('type', secondary.get('type')),
            'description': self._merge_descriptions(
                primary.get('description', ''),
                secondary.get('description', '')
            ),
            'attributes': {**secondary.get('attributes', {}), **primary.get('attributes', {})},
            'aliases': list(set([
                *primary.get('aliases', []),
                *secondary.get('aliases', []),
                secondary['name']  # Add secondary name as alias
            ])),
            'source_ids': [
                primary.get('id'),
                secondary.get('id')
            ],
            'merged_from': [secondary.get('id')],
            'confidence': (
                primary.get('confidence', 1.0) + 
                secondary.get('confidence', 1.0)
            ) / 2
        }
        
        return merged
    
    def _merge_descriptions(self, desc1: str, desc2: str) -> str:
        """Merge two descriptions intelligently"""
        if not desc1:
            return desc2
        if not desc2:
            return desc1
        
        # If descriptions are similar, keep the longer one
        similarity = SequenceMatcher(None, desc1, desc2).ratio()
        if similarity > 0.8:
            return desc1 if len(desc1) >= len(desc2) else desc2
        
        # Otherwise, combine them
        return f"{desc1}. {desc2}"


# Global instance
_entity_resolution_service: Optional[EntityResolutionService] = None


def get_entity_resolution_service() -> EntityResolutionService:
    """Get or create entity resolution service instance"""
    global _entity_resolution_service
    if _entity_resolution_service is None:
        _entity_resolution_service = EntityResolutionService()
    return _entity_resolution_service
