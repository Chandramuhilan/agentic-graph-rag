"""
Dynamic Strategy Selector - Intelligent retrieval strategy selection.

This service dynamically chooses optimal retrieval strategies:
1. Semantic search (vector embeddings)
2. Graph traversal (relationship-based)
3. Metadata filtering (logical constraints)
4. Hybrid combinations

Decisions based on:
- Query characteristics
- Real-time result quality
- Entity/relationship detection
- Confidence scores
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from enum import Enum
import json

from app.utils.config import settings
import openai

logger = logging.getLogger(__name__)


class RetrievalStrategy(str, Enum):
    """Available retrieval strategies"""
    SEMANTIC_SEARCH = "semantic_search"
    GRAPH_TRAVERSAL = "graph_traversal"
    METADATA_FILTERING = "metadata_filtering"
    HYBRID_SEMANTIC_GRAPH = "hybrid_semantic_graph"
    HYBRID_SEMANTIC_METADATA = "hybrid_semantic_metadata"
    HYBRID_GRAPH_METADATA = "hybrid_graph_metadata"
    FULL_HYBRID = "full_hybrid"
    ADAPTIVE = "adaptive"


class DynamicStrategySelector:
    """
    Intelligent strategy selector for retrieval operations.
    
    Analyzes queries and results in real-time to select optimal
    combination of semantic search, graph traversal, and metadata filtering.
    """
    
    def __init__(self):
        self.openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        
        # Strategy selection rules
        self.strategy_rules = {
            "semantic_indicators": [
                "similar", "like", "about", "related to", "meaning",
                "concept", "topic", "describe", "explain", "what is"
            ],
            "graph_indicators": [
                "connected", "related", "between", "path", "relationship",
                "linked", "associated", "connection", "network", "dependency"
            ],
            "metadata_indicators": [
                "type:", "date:", "confidence:", "source:", "author:",
                "filter", "where", "having", "with properties", "exact"
            ],
            "entity_patterns": [
                r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b",  # Proper nouns
            ],
            "relationship_patterns": [
                r"(\w+)\s+(?:of|in|from|to|with|by)\s+(\w+)",  # Relationship phrases
            ]
        }
        
        # Performance weights for strategy selection
        self.performance_weights = {
            "precision": 0.35,
            "recall": 0.25,
            "speed": 0.15,
            "confidence": 0.15,
            "coverage": 0.10
        }
    
    async def select_strategy(
        self,
        query: str,
        context: Optional[Dict[str, Any]] = None,
        previous_results: Optional[List[Dict[str, Any]]] = None,
        user_preferences: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Select optimal retrieval strategy dynamically.
        
        Args:
            query: User query
            context: Additional context (ontology, document scope, etc.)
            previous_results: Results from previous attempts (for adaptation)
            user_preferences: User-specific preferences
        
        Returns:
            {
                "primary_strategy": RetrievalStrategy,
                "fallback_strategies": List[RetrievalStrategy],
                "strategy_weights": Dict[str, float],
                "confidence": float,
                "reasoning": str,
                "execution_plan": Dict
            }
        """
        start_time = datetime.utcnow()
        
        # Analyze query characteristics
        query_features = await self._analyze_query(query)
        
        # Calculate strategy scores
        strategy_scores = await self._calculate_strategy_scores(
            query_features, context, previous_results
        )
        
        # Select primary strategy
        primary_strategy = max(strategy_scores.items(), key=lambda x: x[1])
        
        # Select fallback strategies
        sorted_strategies = sorted(
            strategy_scores.items(), 
            key=lambda x: x[1], 
            reverse=True
        )
        fallback_strategies = [s[0] for s in sorted_strategies[1:4]]
        
        # Build execution plan
        execution_plan = await self._build_execution_plan(
            primary_strategy[0], 
            query_features,
            strategy_scores
        )
        
        # Generate reasoning
        reasoning = await self._generate_reasoning(
            query, query_features, primary_strategy[0], strategy_scores
        )
        
        execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        
        return {
            "primary_strategy": primary_strategy[0],
            "fallback_strategies": fallback_strategies,
            "strategy_weights": strategy_scores,
            "confidence": primary_strategy[1],
            "reasoning": reasoning,
            "execution_plan": execution_plan,
            "query_features": query_features,
            "execution_time_ms": execution_time
        }
    
    async def _analyze_query(self, query: str) -> Dict[str, Any]:
        """
        Analyze query to extract features for strategy selection.
        
        Features:
        - Has semantic intent (conceptual understanding needed)
        - Has graph intent (relationship exploration needed)
        - Has metadata filters (structured filtering needed)
        - Complexity level
        - Entity mentions
        - Relationship mentions
        """
        
        query_lower = query.lower()
        
        # Detect semantic indicators
        semantic_score = sum(
            1 for indicator in self.strategy_rules["semantic_indicators"]
            if indicator in query_lower
        ) / len(self.strategy_rules["semantic_indicators"])
        
        # Detect graph indicators
        graph_score = sum(
            1 for indicator in self.strategy_rules["graph_indicators"]
            if indicator in query_lower
        ) / len(self.strategy_rules["graph_indicators"])
        
        # Detect metadata indicators
        metadata_score = sum(
            1 for indicator in self.strategy_rules["metadata_indicators"]
            if indicator in query_lower
        ) / len(self.strategy_rules["metadata_indicators"])
        
        # Extract entities
        import re
        entities = re.findall(
            self.strategy_rules["entity_patterns"][0], query
        )
        has_entities = len(entities) > 0
        
        # Extract relationships
        relationships = re.findall(
            self.strategy_rules["relationship_patterns"][0], query
        )
        has_relationships = len(relationships) > 0
        
        # Determine complexity
        word_count = len(query.split())
        complexity = "simple" if word_count < 10 else \
                    "moderate" if word_count < 20 else \
                    "complex"
        
        # Detect ambiguity
        ambiguous_terms = ["may", "might", "possibly", "perhaps", "some", "any"]
        has_ambiguity = any(term in query_lower for term in ambiguous_terms)
        
        return {
            "semantic_score": semantic_score,
            "graph_score": graph_score,
            "metadata_score": metadata_score,
            "has_entities": has_entities,
            "entity_count": len(entities),
            "entities": entities,
            "has_relationships": has_relationships,
            "relationship_count": len(relationships),
            "relationships": relationships,
            "complexity": complexity,
            "word_count": word_count,
            "has_ambiguity": has_ambiguity,
            "requires_multi_hop": has_relationships and len(relationships) > 1
        }
    
    async def _calculate_strategy_scores(
        self,
        query_features: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        previous_results: Optional[List[Dict[str, Any]]]
    ) -> Dict[str, float]:
        """Calculate scores for each strategy"""
        
        scores = {}
        
        # Semantic search score
        semantic_base = query_features["semantic_score"] * 0.5
        semantic_complexity = 0.3 if query_features["complexity"] in ["moderate", "complex"] else 0.1
        semantic_ambiguity = 0.2 if query_features["has_ambiguity"] else 0.0
        scores[RetrievalStrategy.SEMANTIC_SEARCH] = min(
            semantic_base + semantic_complexity + semantic_ambiguity, 1.0
        )
        
        # Graph traversal score
        graph_base = query_features["graph_score"] * 0.5
        graph_entities = min(query_features["entity_count"] * 0.15, 0.3)
        graph_relationships = min(query_features["relationship_count"] * 0.2, 0.4)
        scores[RetrievalStrategy.GRAPH_TRAVERSAL] = min(
            graph_base + graph_entities + graph_relationships, 1.0
        )
        
        # Metadata filtering score
        metadata_base = query_features["metadata_score"] * 0.6
        metadata_precision = 0.3 if not query_features["has_ambiguity"] else 0.1
        scores[RetrievalStrategy.METADATA_FILTERING] = min(
            metadata_base + metadata_precision, 1.0
        )
        
        # Hybrid strategies
        scores[RetrievalStrategy.HYBRID_SEMANTIC_GRAPH] = (
            scores[RetrievalStrategy.SEMANTIC_SEARCH] * 0.5 +
            scores[RetrievalStrategy.GRAPH_TRAVERSAL] * 0.5
        )
        
        scores[RetrievalStrategy.HYBRID_SEMANTIC_METADATA] = (
            scores[RetrievalStrategy.SEMANTIC_SEARCH] * 0.6 +
            scores[RetrievalStrategy.METADATA_FILTERING] * 0.4
        )
        
        scores[RetrievalStrategy.HYBRID_GRAPH_METADATA] = (
            scores[RetrievalStrategy.GRAPH_TRAVERSAL] * 0.6 +
            scores[RetrievalStrategy.METADATA_FILTERING] * 0.4
        )
        
        scores[RetrievalStrategy.FULL_HYBRID] = (
            scores[RetrievalStrategy.SEMANTIC_SEARCH] * 0.4 +
            scores[RetrievalStrategy.GRAPH_TRAVERSAL] * 0.35 +
            scores[RetrievalStrategy.METADATA_FILTERING] * 0.25
        )
        
        # Adaptive strategy (learns from previous results)
        if previous_results is not None:
            adaptive_score = await self._calculate_adaptive_score(
                query_features, previous_results
            )
            scores[RetrievalStrategy.ADAPTIVE] = adaptive_score
        else:
            scores[RetrievalStrategy.ADAPTIVE] = 0.7  # Default moderate score
        
        return scores
    
    async def _calculate_adaptive_score(
        self,
        query_features: Dict[str, Any],
        previous_results: List[Dict[str, Any]]
    ) -> float:
        """Calculate adaptive score based on previous result quality"""
        
        if not previous_results:
            return 0.5
        
        # Analyze previous results
        avg_score = sum(r.get("score", 0.5) for r in previous_results) / len(previous_results)
        result_count = len(previous_results)
        
        # Check retrieval methods used
        methods_used = set(
            r.get("retrieval_method", "unknown") for r in previous_results
        )
        
        # Higher adaptive score if previous results were mixed quality
        # (suggests need for adaptive approach)
        if 0.4 < avg_score < 0.75:
            return 0.85
        elif result_count < 5:
            return 0.80  # Too few results, try adaptive
        elif len(methods_used) == 1:
            return 0.75  # Only one method used, try combining
        else:
            return 0.70
    
    async def _build_execution_plan(
        self,
        strategy: str,
        query_features: Dict[str, Any],
        strategy_scores: Dict[str, float]
    ) -> Dict[str, Any]:
        """Build detailed execution plan for selected strategy"""
        
        plan = {
            "strategy": strategy,
            "steps": [],
            "parallel_execution": False,
            "estimated_time_ms": 0
        }
        
        if strategy == RetrievalStrategy.SEMANTIC_SEARCH:
            plan["steps"] = [
                {
                    "step": 1,
                    "action": "Generate query embedding",
                    "method": "embedding_generation",
                    "estimated_time_ms": 100
                },
                {
                    "step": 2,
                    "action": "Vector similarity search",
                    "method": "vector_search",
                    "parameters": {"top_k": 10, "threshold": 0.7},
                    "estimated_time_ms": 200
                },
                {
                    "step": 3,
                    "action": "Rank and filter results",
                    "method": "ranking",
                    "estimated_time_ms": 50
                }
            ]
            plan["estimated_time_ms"] = 350
        
        elif strategy == RetrievalStrategy.GRAPH_TRAVERSAL:
            max_depth = 3 if query_features["requires_multi_hop"] else 2
            plan["steps"] = [
                {
                    "step": 1,
                    "action": "Extract entities from query",
                    "method": "entity_extraction",
                    "estimated_time_ms": 100
                },
                {
                    "step": 2,
                    "action": "Find seed entities in graph",
                    "method": "entity_lookup",
                    "estimated_time_ms": 150
                },
                {
                    "step": 3,
                    "action": f"Traverse graph (max depth: {max_depth})",
                    "method": "graph_traversal",
                    "parameters": {"max_depth": max_depth, "breadth_first": True},
                    "estimated_time_ms": 400
                },
                {
                    "step": 4,
                    "action": "Aggregate relationship paths",
                    "method": "aggregation",
                    "estimated_time_ms": 100
                }
            ]
            plan["estimated_time_ms"] = 750
        
        elif strategy == RetrievalStrategy.METADATA_FILTERING:
            plan["steps"] = [
                {
                    "step": 1,
                    "action": "Parse metadata filters from query",
                    "method": "filter_parsing",
                    "estimated_time_ms": 50
                },
                {
                    "step": 2,
                    "action": "Apply logical filters",
                    "method": "metadata_filtering",
                    "parameters": {"filters": self._extract_filters(query_features)},
                    "estimated_time_ms": 150
                },
                {
                    "step": 3,
                    "action": "Validate and rank results",
                    "method": "validation",
                    "estimated_time_ms": 100
                }
            ]
            plan["estimated_time_ms"] = 300
        
        elif "HYBRID" in strategy:
            # Parallel execution for hybrid strategies
            plan["parallel_execution"] = True
            
            if strategy == RetrievalStrategy.FULL_HYBRID:
                plan["steps"] = [
                    {
                        "step": 1,
                        "action": "Execute all retrieval methods in parallel",
                        "method": "parallel_hybrid",
                        "sub_methods": [
                            "semantic_search",
                            "graph_traversal",
                            "metadata_filtering"
                        ],
                        "estimated_time_ms": 500
                    },
                    {
                        "step": 2,
                        "action": "Fuse and deduplicate results",
                        "method": "result_fusion",
                        "fusion_strategy": "weighted_score",
                        "estimated_time_ms": 200
                    },
                    {
                        "step": 3,
                        "action": "Final ranking and validation",
                        "method": "final_ranking",
                        "estimated_time_ms": 100
                    }
                ]
                plan["estimated_time_ms"] = 800
            else:
                # Partial hybrid
                plan["steps"] = [
                    {
                        "step": 1,
                        "action": f"Execute {strategy.replace('HYBRID_', '')} methods",
                        "method": "partial_hybrid",
                        "estimated_time_ms": 600
                    },
                    {
                        "step": 2,
                        "action": "Fuse results",
                        "method": "result_fusion",
                        "estimated_time_ms": 150
                    }
                ]
                plan["estimated_time_ms"] = 750
        
        elif strategy == RetrievalStrategy.ADAPTIVE:
            plan["steps"] = [
                {
                    "step": 1,
                    "action": "Start with highest-scoring strategy",
                    "method": "initial_retrieval",
                    "estimated_time_ms": 300
                },
                {
                    "step": 2,
                    "action": "Evaluate result quality",
                    "method": "quality_evaluation",
                    "estimated_time_ms": 50
                },
                {
                    "step": 3,
                    "action": "Adapt strategy if needed",
                    "method": "strategy_adaptation",
                    "conditional": True,
                    "estimated_time_ms": 400
                }
            ]
            plan["estimated_time_ms"] = 750
        
        return plan
    
    def _extract_filters(self, query_features: Dict[str, Any]) -> Dict[str, Any]:
        """Extract metadata filters from query features"""
        # This would be implemented based on query analysis
        return {
            "entity_types": query_features.get("entities", []),
            "min_confidence": 0.75,
            "max_results": 20
        }
    
    async def _generate_reasoning(
        self,
        query: str,
        query_features: Dict[str, Any],
        selected_strategy: str,
        strategy_scores: Dict[str, float]
    ) -> str:
        """Generate human-readable reasoning for strategy selection"""
        
        reasoning_parts = []
        
        # Query characteristics
        reasoning_parts.append(
            f"Query complexity: {query_features['complexity']} "
            f"({query_features['word_count']} words)"
        )
        
        # Feature detection
        if query_features["has_entities"]:
            reasoning_parts.append(
                f"Detected {query_features['entity_count']} entities: "
                f"{', '.join(query_features['entities'][:3])}"
            )
        
        if query_features["has_relationships"]:
            reasoning_parts.append(
                f"Detected {query_features['relationship_count']} relationships"
            )
        
        # Strategy selection reason
        strategy_name = selected_strategy.replace("_", " ").title()
        score = strategy_scores[selected_strategy]
        reasoning_parts.append(
            f"Selected {strategy_name} (confidence: {score:.2f})"
        )
        
        # Key factors
        if query_features["semantic_score"] > 0.5:
            reasoning_parts.append("High semantic intent detected")
        if query_features["graph_score"] > 0.5:
            reasoning_parts.append("Relationship exploration required")
        if query_features["metadata_score"] > 0.3:
            reasoning_parts.append("Structured filtering available")
        
        return " • ".join(reasoning_parts)
    
    async def evaluate_strategy_performance(
        self,
        strategy: str,
        query: str,
        results: List[Dict[str, Any]],
        execution_time_ms: int
    ) -> Dict[str, Any]:
        """
        Evaluate performance of selected strategy.
        
        Returns metrics for learning and adaptation.
        """
        
        if not results:
            return {
                "strategy": strategy,
                "precision": 0.0,
                "recall": 0.0,
                "speed_score": 1.0 if execution_time_ms < 500 else 0.5,
                "confidence": 0.0,
                "coverage": 0.0,
                "overall_score": 0.0
            }
        
        # Calculate metrics
        avg_score = sum(r.get("score", 0.5) for r in results) / len(results)
        precision = sum(1 for r in results if r.get("score", 0) >= 0.7) / len(results)
        
        unique_sources = len(set(
            r.get("metadata", {}).get("source_document", "") for r in results
        ))
        coverage = min(unique_sources / 5.0, 1.0)
        
        speed_score = max(0, 1.0 - (execution_time_ms / 2000.0))
        
        # Overall weighted score
        overall = (
            precision * self.performance_weights["precision"] +
            coverage * self.performance_weights["coverage"] +
            speed_score * self.performance_weights["speed"] +
            avg_score * self.performance_weights["confidence"]
        )
        
        return {
            "strategy": strategy,
            "precision": precision,
            "recall": coverage,  # Using coverage as proxy for recall
            "speed_score": speed_score,
            "confidence": avg_score,
            "coverage": coverage,
            "overall_score": overall,
            "result_count": len(results),
            "execution_time_ms": execution_time_ms
        }


# Export
__all__ = ['DynamicStrategySelector', 'RetrievalStrategy']
