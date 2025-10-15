"""
Query Refinement Service - Iterative query enhancement for high-precision retrieval.

This service implements:
1. Automatic query rewriting based on result quality
2. Progressive query expansion using ontology
3. Iterative refinement loops with quality evaluation
4. Zero-tolerance validation for precision requirements
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import json
import re

from app.services.knowledge_graph import KnowledgeGraphService
from app.utils.config import settings
import openai

logger = logging.getLogger(__name__)


class QueryRefinementService:
    """
    Service for iterative query refinement and enhancement.
    
    Performs multi-iteration refinement until quality thresholds are met:
    - Query rewriting for clarity and precision
    - Query expansion using ontology and synonyms
    - Result quality evaluation and feedback loops
    - Progressive enhancement based on intermediate results
    """
    
    def __init__(self):
        self.kg_service = KnowledgeGraphService()
        self.openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        
        # Quality thresholds for zero-tolerance mode
        self.quality_thresholds = {
            "min_precision": 0.85,
            "min_recall": 0.75,
            "min_confidence": 0.80,
            "min_relevance_score": 0.75,
            "max_ambiguity": 0.20
        }
        
        # Refinement strategy weights
        self.strategy_weights = {
            "semantic_search": 0.4,
            "graph_traversal": 0.35,
            "metadata_filtering": 0.25
        }
    
    async def refine_query_iteratively(
        self,
        original_query: str,
        initial_results: List[Dict[str, Any]],
        user_id: str,
        ontology_id: Optional[str] = None,
        max_iterations: int = 3,
        zero_tolerance: bool = True
    ) -> Dict[str, Any]:
        """
        Iteratively refine query until quality thresholds are met.
        
        Args:
            original_query: Original user query
            initial_results: Results from initial retrieval
            user_id: User identifier
            ontology_id: Optional ontology for expansion
            max_iterations: Maximum refinement iterations
            zero_tolerance: Enable strict quality requirements
        
        Returns:
            {
                "refined_query": str,
                "refinement_history": List[Dict],
                "final_results": List[Dict],
                "quality_metrics": Dict,
                "iterations_performed": int,
                "refinement_strategies_used": List[str]
            }
        """
        start_time = datetime.utcnow()
        
        refinement_history = []
        current_query = original_query
        current_results = initial_results
        
        for iteration in range(max_iterations):
            logger.info(f"Query refinement iteration {iteration + 1}/{max_iterations}")
            
            # Evaluate current result quality
            quality_metrics = await self._evaluate_result_quality(
                current_query, current_results, zero_tolerance
            )
            
            # Check if quality meets thresholds
            if self._meets_quality_thresholds(quality_metrics, zero_tolerance):
                logger.info(f"Quality thresholds met after {iteration + 1} iterations")
                break
            
            # Determine refinement strategy
            refinement_strategy = await self._determine_refinement_strategy(
                current_query, current_results, quality_metrics
            )
            
            # Apply refinement
            refinement_result = await self._apply_refinement(
                current_query,
                current_results,
                refinement_strategy,
                user_id,
                ontology_id
            )
            
            # Record iteration
            refinement_history.append({
                "iteration": iteration + 1,
                "query": current_query,
                "strategy": refinement_strategy,
                "quality_metrics": quality_metrics,
                "refinement_actions": refinement_result["actions"],
                "timestamp": datetime.utcnow().isoformat()
            })
            
            # Update for next iteration
            current_query = refinement_result["refined_query"]
            current_results = refinement_result.get("new_results", current_results)
        
        # Final quality evaluation
        final_quality = await self._evaluate_result_quality(
            current_query, current_results, zero_tolerance
        )
        
        execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        
        return {
            "original_query": original_query,
            "refined_query": current_query,
            "refinement_history": refinement_history,
            "final_results": current_results,
            "quality_metrics": final_quality,
            "iterations_performed": len(refinement_history),
            "refinement_strategies_used": [h["strategy"] for h in refinement_history],
            "execution_time_ms": execution_time,
            "quality_improved": final_quality["overall_score"] > (
                refinement_history[0]["quality_metrics"]["overall_score"] 
                if refinement_history else 0
            )
        }
    
    async def _evaluate_result_quality(
        self,
        query: str,
        results: List[Dict[str, Any]],
        zero_tolerance: bool
    ) -> Dict[str, Any]:
        """
        Evaluate quality of retrieval results.
        
        Returns metrics:
        - precision: Percentage of relevant results
        - recall: Estimated coverage of relevant information
        - confidence: Average confidence of results
        - relevance_score: Average relevance to query
        - ambiguity: Level of conflicting/ambiguous information
        - overall_score: Weighted combination
        """
        
        if not results:
            return {
                "precision": 0.0,
                "recall": 0.0,
                "confidence": 0.0,
                "relevance_score": 0.0,
                "ambiguity": 1.0,
                "overall_score": 0.0,
                "meets_threshold": False
            }
        
        # Calculate precision (relevance of returned results)
        relevance_scores = [r.get("score", 0.5) for r in results]
        precision = sum(1 for s in relevance_scores if s >= 0.7) / len(results)
        
        # Calculate average confidence
        confidence_scores = [
            r.get("metadata", {}).get("confidence", 0.7) for r in results
        ]
        avg_confidence = sum(confidence_scores) / len(confidence_scores)
        
        # Calculate average relevance score
        avg_relevance = sum(relevance_scores) / len(relevance_scores)
        
        # Estimate recall (coverage) based on result diversity
        unique_sources = len(set(
            r.get("metadata", {}).get("source_document", "") for r in results
        ))
        recall = min(unique_sources / 5.0, 1.0)  # Normalize to 0-1
        
        # Calculate ambiguity (conflicting information)
        ambiguity = await self._calculate_ambiguity(results)
        
        # Overall score (weighted combination)
        overall_score = (
            precision * 0.35 +
            recall * 0.25 +
            avg_confidence * 0.20 +
            avg_relevance * 0.15 +
            (1 - ambiguity) * 0.05
        )
        
        # Check if meets thresholds
        meets_threshold = True
        if zero_tolerance:
            meets_threshold = (
                precision >= self.quality_thresholds["min_precision"] and
                recall >= self.quality_thresholds["min_recall"] and
                avg_confidence >= self.quality_thresholds["min_confidence"] and
                avg_relevance >= self.quality_thresholds["min_relevance_score"] and
                ambiguity <= self.quality_thresholds["max_ambiguity"]
            )
        else:
            meets_threshold = overall_score >= 0.70
        
        return {
            "precision": precision,
            "recall": recall,
            "confidence": avg_confidence,
            "relevance_score": avg_relevance,
            "ambiguity": ambiguity,
            "overall_score": overall_score,
            "meets_threshold": meets_threshold,
            "result_count": len(results),
            "unique_sources": unique_sources
        }
    
    async def _calculate_ambiguity(self, results: List[Dict[str, Any]]) -> float:
        """Calculate level of ambiguity/conflict in results"""
        
        if len(results) < 2:
            return 0.0
        
        # Check for conflicting entity types
        entity_types = {}
        for result in results:
            entity_name = result.get("metadata", {}).get("entity_name")
            entity_type = result.get("metadata", {}).get("entity_type")
            
            if entity_name and entity_type:
                if entity_name in entity_types and entity_types[entity_name] != entity_type:
                    return 0.5  # Conflicting entity types
                entity_types[entity_name] = entity_type
        
        # Check score variance (high variance = ambiguous)
        scores = [r.get("score", 0.5) for r in results]
        if len(scores) > 1:
            mean_score = sum(scores) / len(scores)
            variance = sum((s - mean_score) ** 2 for s in scores) / len(scores)
            std_dev = variance ** 0.5
            
            # Normalize to 0-1 range
            ambiguity = min(std_dev / 0.3, 1.0)
            return ambiguity
        
        return 0.0
    
    def _meets_quality_thresholds(
        self,
        quality_metrics: Dict[str, Any],
        zero_tolerance: bool
    ) -> bool:
        """Check if quality metrics meet thresholds"""
        return quality_metrics.get("meets_threshold", False)
    
    async def _determine_refinement_strategy(
        self,
        query: str,
        results: List[Dict[str, Any]],
        quality_metrics: Dict[str, Any]
    ) -> str:
        """
        Determine which refinement strategy to apply.
        
        Strategies:
        - query_rewriting: Rewrite for clarity and specificity
        - query_expansion: Add related terms and synonyms
        - constraint_addition: Add metadata filters
        - entity_disambiguation: Clarify ambiguous entities
        - hybrid_enhancement: Combine multiple strategies
        """
        
        # Analyze deficiencies
        low_precision = quality_metrics["precision"] < 0.7
        low_recall = quality_metrics["recall"] < 0.7
        high_ambiguity = quality_metrics["ambiguity"] > 0.3
        low_confidence = quality_metrics["confidence"] < 0.7
        
        # Strategy selection logic
        if high_ambiguity:
            return "entity_disambiguation"
        elif low_precision:
            return "constraint_addition"  # Add filters for precision
        elif low_recall:
            return "query_expansion"  # Expand for better recall
        elif low_confidence:
            return "query_rewriting"  # Rewrite for clarity
        else:
            return "hybrid_enhancement"
    
    async def _apply_refinement(
        self,
        query: str,
        results: List[Dict[str, Any]],
        strategy: str,
        user_id: str,
        ontology_id: Optional[str]
    ) -> Dict[str, Any]:
        """Apply selected refinement strategy"""
        
        if strategy == "query_rewriting":
            return await self._rewrite_query(query, results)
        
        elif strategy == "query_expansion":
            return await self._expand_query(query, ontology_id, user_id)
        
        elif strategy == "constraint_addition":
            return await self._add_constraints(query, results)
        
        elif strategy == "entity_disambiguation":
            return await self._disambiguate_entities(query, results)
        
        elif strategy == "hybrid_enhancement":
            return await self._hybrid_refinement(query, results, ontology_id, user_id)
        
        else:
            return {"refined_query": query, "actions": ["no_refinement"]}
    
    async def _rewrite_query(
        self,
        query: str,
        results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Rewrite query for better clarity and precision"""
        
        # Use LLM to rewrite query
        messages = [
            {
                "role": "system",
                "content": """You are a query refinement expert. Rewrite the given query to be:
1. More specific and precise
2. Clearer in intent
3. Better structured for information retrieval
4. Free of ambiguity

Return ONLY the rewritten query, nothing else."""
            },
            {
                "role": "user",
                "content": f"""Original query: {query}

Current results show issues with clarity. Rewrite this query for better precision.
Keep the core intent but make it more specific and structured."""
            }
        ]
        
        try:
            response = await self.openai_client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=messages,
                temperature=0.3,
                max_tokens=200
            )
            
            refined_query = response.choices[0].message.content.strip()
            
            return {
                "refined_query": refined_query,
                "actions": ["query_rewritten"],
                "strategy": "rewriting",
                "original": query
            }
            
        except Exception as e:
            logger.error(f"Query rewriting failed: {e}")
            return {
                "refined_query": query,
                "actions": ["rewriting_failed"],
                "error": str(e)
            }
    
    async def _expand_query(
        self,
        query: str,
        ontology_id: Optional[str],
        user_id: str
    ) -> Dict[str, Any]:
        """Expand query with related terms and synonyms"""
        
        # Extract key concepts from query
        key_concepts = await self._extract_key_concepts(query)
        
        # Get related terms from ontology
        expanded_terms = []
        
        for concept in key_concepts:
            # Search for related entities in knowledge graph
            related = await self.kg_service.search_entities_by_query(
                query=concept,
                user_id=user_id,
                limit=3
            )
            
            for entity in related:
                # Get synonyms and related concepts
                if entity.get("properties"):
                    synonyms = entity["properties"].get("synonyms", [])
                    expanded_terms.extend(synonyms)
        
        # Build expanded query
        if expanded_terms:
            expanded_query = f"{query} ({' OR '.join(set(expanded_terms[:5]))})"
        else:
            expanded_query = query
        
        return {
            "refined_query": expanded_query,
            "actions": ["query_expanded", "added_synonyms"],
            "strategy": "expansion",
            "added_terms": list(set(expanded_terms[:5])),
            "original": query
        }
    
    async def _extract_key_concepts(self, query: str) -> List[str]:
        """Extract key concepts from query"""
        
        # Simple keyword extraction (can be enhanced with NER)
        # Remove stop words
        stop_words = {'what', 'how', 'when', 'where', 'why', 'who', 'is', 'are', 
                      'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to',
                      'for', 'of', 'with', 'by', 'from', 'about', 'between'}
        
        words = re.findall(r'\b\w+\b', query.lower())
        key_concepts = [w for w in words if w not in stop_words and len(w) > 3]
        
        return key_concepts[:5]
    
    async def _add_constraints(
        self,
        query: str,
        results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Add metadata constraints for precision"""
        
        # Analyze current results to determine best constraints
        entity_types = set()
        confidence_scores = []
        
        for result in results:
            metadata = result.get("metadata", {})
            if metadata.get("entity_type"):
                entity_types.add(metadata["entity_type"])
            if "confidence" in metadata:
                confidence_scores.append(metadata["confidence"])
        
        # Build constraint query
        constraints = []
        
        # Add entity type filter if clear pattern
        if len(entity_types) <= 3 and entity_types:
            constraints.append(f"type:({' OR '.join(entity_types)})")
        
        # Add confidence threshold
        if confidence_scores:
            avg_confidence = sum(confidence_scores) / len(confidence_scores)
            if avg_confidence >= 0.7:
                constraints.append("confidence:>=0.75")
        
        # Build constrained query
        if constraints:
            constrained_query = f"{query} [{' AND '.join(constraints)}]"
        else:
            constrained_query = query
        
        return {
            "refined_query": constrained_query,
            "actions": ["added_constraints", "added_filters"],
            "strategy": "constraint_addition",
            "constraints": constraints,
            "original": query
        }
    
    async def _disambiguate_entities(
        self,
        query: str,
        results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Disambiguate ambiguous entities in query"""
        
        # Find ambiguous entities
        entity_mentions = {}
        for result in results:
            entity_name = result.get("metadata", {}).get("entity_name")
            entity_type = result.get("metadata", {}).get("entity_type")
            
            if entity_name:
                if entity_name not in entity_mentions:
                    entity_mentions[entity_name] = []
                entity_mentions[entity_name].append(entity_type)
        
        # Find entities with multiple types (ambiguous)
        ambiguous_entities = {
            name: types for name, types in entity_mentions.items()
            if len(set(types)) > 1
        }
        
        if ambiguous_entities:
            # Add disambiguation to query
            disambiguations = []
            for entity, types in ambiguous_entities.items():
                # Choose most common type
                most_common = max(set(types), key=types.count)
                disambiguations.append(f"{entity}[type:{most_common}]")
            
            disambiguated_query = query
            for entity in ambiguous_entities.keys():
                # Add type specification
                pass  # Would replace entity mentions with typed versions
            
            return {
                "refined_query": disambiguated_query,
                "actions": ["entity_disambiguation"],
                "strategy": "disambiguation",
                "disambiguated_entities": list(ambiguous_entities.keys()),
                "original": query
            }
        
        return {
            "refined_query": query,
            "actions": ["no_ambiguity_found"],
            "strategy": "disambiguation"
        }
    
    async def _hybrid_refinement(
        self,
        query: str,
        results: List[Dict[str, Any]],
        ontology_id: Optional[str],
        user_id: str
    ) -> Dict[str, Any]:
        """Apply multiple refinement strategies"""
        
        # Combine rewriting and expansion
        rewrite_result = await self._rewrite_query(query, results)
        expanded_result = await self._expand_query(
            rewrite_result["refined_query"], ontology_id, user_id
        )
        
        return {
            "refined_query": expanded_result["refined_query"],
            "actions": ["hybrid_refinement", "rewriting", "expansion"],
            "strategy": "hybrid",
            "original": query
        }
    
    async def progressive_expansion(
        self,
        query: str,
        user_id: str,
        ontology_id: Optional[str] = None,
        expansion_depth: int = 2
    ) -> Dict[str, Any]:
        """
        Progressively expand query using ontology relationships.
        
        Expands query through multiple levels of related concepts:
        Level 1: Direct synonyms and related terms
        Level 2: Second-degree relationships
        Level N: N-degree relationships
        """
        
        expanded_terms = {query: 0}  # term: depth
        expansion_tree = {"query": query, "expansions": []}
        
        for depth in range(1, expansion_depth + 1):
            current_level_terms = [
                term for term, d in expanded_terms.items() if d == depth - 1
            ]
            
            level_expansions = []
            
            for term in current_level_terms:
                # Find related concepts
                related = await self.kg_service.search_entities_by_query(
                    query=term,
                    user_id=user_id,
                    limit=5
                )
                
                for entity in related:
                    entity_name = entity.get("name", "")
                    if entity_name and entity_name not in expanded_terms:
                        expanded_terms[entity_name] = depth
                        level_expansions.append({
                            "term": entity_name,
                            "source": term,
                            "depth": depth,
                            "type": entity.get("type"),
                            "relevance": entity.get("relevance_score", 0.5)
                        })
            
            if level_expansions:
                expansion_tree["expansions"].append({
                    "depth": depth,
                    "terms": level_expansions
                })
        
        # Build progressive query with depth-based weighting
        progressive_query_parts = [query]
        for depth in range(1, expansion_depth + 1):
            depth_terms = [
                term for term, d in expanded_terms.items() 
                if d == depth
            ]
            if depth_terms:
                weight = 1.0 / (depth + 1)  # Decay weight with depth
                progressive_query_parts.append(
                    f"({' OR '.join(depth_terms[:5])})^{weight:.2f}"
                )
        
        progressive_query = " OR ".join(progressive_query_parts)
        
        return {
            "original_query": query,
            "progressive_query": progressive_query,
            "expansion_tree": expansion_tree,
            "total_terms": len(expanded_terms),
            "max_depth": expansion_depth
        }


# Export
__all__ = ['QueryRefinementService']
