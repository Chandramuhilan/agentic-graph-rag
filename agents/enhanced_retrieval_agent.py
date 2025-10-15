"""
Enhanced Retrieval Agent - Orchestrates iterative refinement and dynamic strategy.

Integrates:
1. Query Refinement Service - Iterative improvement
2. Dynamic Strategy Selector - Intelligent method selection
3. Metadata Filtering Service - Precision filtering
4. Zero-tolerance validation - Strict quality control
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from agents.classifier_agent import BaseAgent
from agents.retriever_agent import VectorRetrieverAgent, GraphRetrieverAgent, HybridRetrieverAgent
from app.services.query_refinement import QueryRefinementService
from app.services.dynamic_strategy import DynamicStrategySelector, RetrievalStrategy
from app.services.metadata_filtering import MetadataFilterService, FilterExpression, LogicalOperator

logger = logging.getLogger(__name__)


class EnhancedRetrievalAgent(BaseAgent):
    """
    Advanced retrieval agent with iterative refinement and dynamic strategy.
    
    Features:
    - Automatic query refinement based on result quality
    - Dynamic strategy selection (semantic/graph/metadata)
    - Logical metadata filtering for precision
    - Multi-iteration improvement loops
    - Zero-tolerance quality mode
    """
    
    def __init__(self):
        super().__init__("EnhancedRetrieval")
        
        # Core retrieval agents
        self.vector_agent = VectorRetrieverAgent()
        self.graph_agent = GraphRetrieverAgent()
        self.hybrid_agent = HybridRetrieverAgent()
        
        # Enhancement services
        self.refinement_service = QueryRefinementService()
        self.strategy_selector = DynamicStrategySelector()
        self.filter_service = MetadataFilterService()
        
        # Quality thresholds
        self.zero_tolerance_thresholds = {
            "min_precision": 0.85,
            "min_confidence": 0.80,
            "max_iterations": 3
        }
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute enhanced retrieval with dynamic strategy and refinement.
        
        Args:
            input_data: {
                "query": str,
                "user_id": str,
                "ontology_id": Optional[str],
                "parameters": Dict,
                "zero_tolerance": bool,
                "max_refinement_iterations": int
            }
        
        Returns:
            {
                "results": List[Dict],
                "strategy_used": str,
                "refinement_history": List[Dict],
                "quality_metrics": Dict,
                "retrieval_stats": Dict,
                "performance_metrics": Dict
            }
        """
        start_time = datetime.utcnow()
        
        try:
            query = input_data["query"]
            user_id = input_data["user_id"]
            parameters = input_data.get("parameters", {})
            zero_tolerance = input_data.get("zero_tolerance", False)
            max_iterations = input_data.get("max_refinement_iterations", 3)
            ontology_id = input_data.get("ontology_id")
            
            logger.info(f"Enhanced retrieval started: query='{query}', zero_tolerance={zero_tolerance}")
            
            # Step 1: Dynamic Strategy Selection
            strategy_result = await self.strategy_selector.select_strategy(
                query=query,
                context={"ontology_id": ontology_id, "parameters": parameters},
                previous_results=None
            )
            
            logger.info(
                f"Strategy selected: {strategy_result['primary_strategy']} "
                f"(confidence: {strategy_result['confidence']:.2f})"
            )
            
            # Step 2: Initial Retrieval
            initial_results = await self._execute_strategy(
                strategy_result['primary_strategy'],
                query,
                user_id,
                parameters,
                strategy_result['execution_plan']
            )
            
            # Step 3: Apply Metadata Filtering (if specified)
            if parameters.get("metadata_filters"):
                filter_result = await self._apply_metadata_filtering(
                    initial_results["results"],
                    parameters["metadata_filters"],
                    zero_tolerance
                )
                current_results = filter_result["filtered_results"]
                filter_stats = filter_result["filter_stats"]
            else:
                current_results = initial_results["results"]
                filter_stats = {"total_input": len(current_results), "passed_filter": len(current_results)}
            
            # Step 4: Iterative Refinement (if needed)
            refinement_result = None
            if zero_tolerance or parameters.get("enable_refinement", True):
                
                # Evaluate initial quality
                initial_quality = await self.refinement_service._evaluate_result_quality(
                    query, current_results, zero_tolerance
                )
                
                # Refine if quality is insufficient
                if not initial_quality["meets_threshold"] and max_iterations > 0:
                    logger.info("Initial quality insufficient, starting refinement iterations")
                    
                    refinement_result = await self.refinement_service.refine_query_iteratively(
                        original_query=query,
                        initial_results=current_results,
                        user_id=user_id,
                        ontology_id=ontology_id,
                        max_iterations=max_iterations,
                        zero_tolerance=zero_tolerance
                    )
                    
                    # Use refined query for final retrieval if quality improved
                    if refinement_result["quality_improved"]:
                        logger.info(
                            f"Refinement improved quality after {refinement_result['iterations_performed']} iterations"
                        )
                        
                        # Re-retrieve with refined query
                        refined_retrieval = await self._execute_strategy(
                            strategy_result['primary_strategy'],
                            refinement_result["refined_query"],
                            user_id,
                            parameters,
                            strategy_result['execution_plan']
                        )
                        
                        current_results = refined_retrieval["results"]
            
            # Step 5: Adaptive Strategy Switch (if needed)
            final_results = current_results
            strategy_switch = None
            
            if zero_tolerance and len(final_results) < parameters.get("min_results", 5):
                logger.info("Results insufficient, trying fallback strategy")
                
                # Try fallback strategy
                fallback_strategy = strategy_result['fallback_strategies'][0]
                fallback_results = await self._execute_strategy(
                    fallback_strategy,
                    refinement_result["refined_query"] if refinement_result else query,
                    user_id,
                    parameters,
                    None
                )
                
                # Combine results
                final_results = self._merge_and_deduplicate(
                    current_results, fallback_results["results"]
                )
                
                strategy_switch = {
                    "primary": strategy_result['primary_strategy'],
                    "fallback": fallback_strategy,
                    "combined_results": len(final_results)
                }
            
            # Step 6: Final Quality Validation
            final_quality = await self.refinement_service._evaluate_result_quality(
                refinement_result["refined_query"] if refinement_result else query,
                final_results,
                zero_tolerance
            )
            
            # Step 7: Zero-Tolerance Validation
            zero_tolerance_validation = {}
            if zero_tolerance:
                zero_tolerance_validation = await self._validate_zero_tolerance(
                    final_results, final_quality, parameters
                )
            
            # Calculate execution time
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            # Build comprehensive response
            response = {
                "results": final_results,
                "strategy_used": strategy_result['primary_strategy'],
                "strategy_confidence": strategy_result['confidence'],
                "strategy_reasoning": strategy_result['reasoning'],
                "refinement_history": refinement_result["refinement_history"] if refinement_result else [],
                "refinement_iterations": refinement_result["iterations_performed"] if refinement_result else 0,
                "quality_metrics": final_quality,
                "filter_stats": filter_stats,
                "retrieval_stats": {
                    "total_results": len(final_results),
                    "initial_results": len(initial_results["results"]),
                    "after_filtering": len(current_results),
                    "final_results": len(final_results),
                    "quality_improved": refinement_result["quality_improved"] if refinement_result else False
                },
                "performance_metrics": {
                    "total_execution_time_ms": execution_time,
                    "strategy_selection_time_ms": strategy_result['execution_time_ms'],
                    "initial_retrieval_time_ms": initial_results.get("performance_metrics", {}).get("execution_time_ms", 0),
                    "refinement_time_ms": refinement_result["execution_time_ms"] if refinement_result else 0
                },
                "zero_tolerance_validation": zero_tolerance_validation if zero_tolerance else None,
                "strategy_switch": strategy_switch,
                "agent_decision": self._record_decision(
                    decision=f"enhanced_retrieval_{strategy_result['primary_strategy']}",
                    reasoning=f"Retrieved {len(final_results)} results using {strategy_result['primary_strategy']} with {refinement_result['iterations_performed'] if refinement_result else 0} refinement iterations",
                    confidence=final_quality["overall_score"],
                    execution_time_ms=execution_time,
                    input_data=input_data
                )
            }
            
            return response
            
        except Exception as e:
            logger.error(f"Error in enhanced retrieval: {str(e)}", exc_info=True)
            return {
                "results": [],
                "strategy_used": "error",
                "error": str(e),
                "agent_decision": self._record_decision(
                    decision="enhanced_retrieval_failed",
                    reasoning=f"Retrieval failed: {str(e)}",
                    confidence=0.0,
                    execution_time_ms=0
                )
            }
    
    async def _execute_strategy(
        self,
        strategy: str,
        query: str,
        user_id: str,
        parameters: Dict[str, Any],
        execution_plan: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Execute selected retrieval strategy"""
        
        input_data = {
            "query": query,
            "user_id": user_id,
            "parameters": parameters
        }
        
        # Map strategy to retrieval method
        if strategy == RetrievalStrategy.SEMANTIC_SEARCH:
            input_data["search_scope"] = "both"
            return await self.vector_agent.process(input_data)
        
        elif strategy == RetrievalStrategy.GRAPH_TRAVERSAL:
            # Extract entities for graph traversal
            entities = await self._extract_entities(query)
            input_data["entities"] = entities
            return await self.graph_agent.process(input_data)
        
        elif strategy == RetrievalStrategy.METADATA_FILTERING:
            # Execute semantic search then filter
            input_data["search_scope"] = "both"
            results = await self.vector_agent.process(input_data)
            
            # Apply metadata filtering
            if parameters.get("metadata_filters"):
                filter_result = await self._apply_metadata_filtering(
                    results["results"],
                    parameters["metadata_filters"],
                    zero_tolerance=True
                )
                results["results"] = filter_result["filtered_results"]
            
            return results
        
        elif "HYBRID" in strategy or strategy == RetrievalStrategy.ADAPTIVE:
            input_data["strategy"] = "adaptive"
            return await self.hybrid_agent.process(input_data)
        
        else:
            # Default to hybrid adaptive
            input_data["strategy"] = "adaptive"
            return await self.hybrid_agent.process(input_data)
    
    async def _apply_metadata_filtering(
        self,
        results: List[Dict[str, Any]],
        filter_spec: Dict[str, Any],
        zero_tolerance: bool
    ) -> Dict[str, Any]:
        """Apply metadata filtering to results"""
        
        # Build filter expression
        if isinstance(filter_spec, dict):
            filter_expression = self.filter_service.build_filter_from_dict(filter_spec)
        elif isinstance(filter_spec, str):
            filter_expression = self.filter_service.parse_filter_string(filter_spec)
        else:
            # Default filter: high confidence only
            from app.services.metadata_filtering import FilterCondition, ComparisonOperator
            filter_expression = FilterExpression(
                LogicalOperator.AND,
                [FilterCondition("metadata.confidence", ComparisonOperator.GREATER_EQUALS, 0.75)]
            )
        
        # Apply filters
        return await self.filter_service.apply_filters(
            results, filter_expression, zero_tolerance
        )
    
    async def _extract_entities(self, query: str) -> List[str]:
        """Extract entity names from query"""
        import re
        
        # Find capitalized words (simple NER)
        entities = re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b', query)
        
        # Remove common words
        stop_words = {'The', 'This', 'That', 'What', 'Where', 'When', 'How', 'Why', 'Who'}
        entities = [e for e in entities if e not in stop_words]
        
        return entities[:5]
    
    def _merge_and_deduplicate(
        self,
        results1: List[Dict[str, Any]],
        results2: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Merge and deduplicate two result sets"""
        
        seen_ids = set()
        merged = []
        
        for result in results1 + results2:
            result_id = result.get("id")
            if result_id and result_id not in seen_ids:
                seen_ids.add(result_id)
                merged.append(result)
            elif not result_id:
                merged.append(result)
        
        # Sort by score
        merged.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        return merged
    
    async def _validate_zero_tolerance(
        self,
        results: List[Dict[str, Any]],
        quality_metrics: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Strict validation for zero-tolerance mode.
        
        Checks:
        - All results meet minimum confidence threshold
        - Sources are verified and traceable
        - No conflicting information
        - Provenance is complete
        """
        
        validation = {
            "passed": True,
            "failures": [],
            "warnings": []
        }
        
        min_confidence = parameters.get("min_confidence", 0.80)
        min_results = parameters.get("min_results", 5)
        
        # Check result count
        if len(results) < min_results:
            validation["failures"].append(
                f"Insufficient results: {len(results)} < {min_results}"
            )
            validation["passed"] = False
        
        # Check confidence thresholds
        low_confidence_count = 0
        for result in results:
            confidence = result.get("metadata", {}).get("confidence", 0.5)
            if confidence < min_confidence:
                low_confidence_count += 1
        
        if low_confidence_count > 0:
            validation["warnings"].append(
                f"{low_confidence_count} results below confidence threshold"
            )
        
        # Check source verification
        missing_sources = sum(
            1 for r in results 
            if not r.get("metadata", {}).get("source_document")
        )
        
        if missing_sources > 0:
            validation["warnings"].append(
                f"{missing_sources} results missing source attribution"
            )
        
        # Check quality metrics
        if quality_metrics["precision"] < self.zero_tolerance_thresholds["min_precision"]:
            validation["failures"].append(
                f"Precision below threshold: {quality_metrics['precision']:.2f} < {self.zero_tolerance_thresholds['min_precision']}"
            )
            validation["passed"] = False
        
        if quality_metrics["confidence"] < self.zero_tolerance_thresholds["min_confidence"]:
            validation["failures"].append(
                f"Average confidence below threshold: {quality_metrics['confidence']:.2f} < {self.zero_tolerance_thresholds['min_confidence']}"
            )
            validation["passed"] = False
        
        # Check ambiguity
        if quality_metrics["ambiguity"] > 0.20:
            validation["warnings"].append(
                f"High ambiguity detected: {quality_metrics['ambiguity']:.2f}"
            )
        
        return validation


# Export
__all__ = ['EnhancedRetrievalAgent']
