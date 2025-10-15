import asyncio
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import json

from agents.classifier_agent import BaseAgent
from vector_index.embedding_utils import embedding_service
from vector_index.pinecone_client import pinecone_client
from app.services.knowledge_graph import KnowledgeGraphService

logger = logging.getLogger(__name__)

class VectorRetrieverAgent(BaseAgent):
    """
    Agent specialized in vector-based semantic retrieval.
    
    Handles embedding-based similarity searches across:
    - Document chunks
    - Entity descriptions
    - Relation descriptions
    """
    
    def __init__(self):
        super().__init__("VectorRetriever")
        self.embedding_service = embedding_service
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform vector-based retrieval.
        
        Args:
            input_data: {
                "query": str,
                "parameters": Dict,
                "user_id": str,
                "search_scope": str
            }
        
        Returns:
            {
                "results": List[Dict],
                "retrieval_stats": Dict,
                "performance_metrics": Dict
            }
        """
        start_time = datetime.utcnow()
        
        try:
            query = input_data["query"]
            parameters = input_data.get("parameters", {})
            user_id = input_data["user_id"]
            search_scope = input_data.get("search_scope", "both")
            
            # Extract parameters
            top_k = parameters.get("top_k", 10)
            threshold = parameters.get("threshold", 0.7)
            document_ids = parameters.get("document_ids")
            entity_types = parameters.get("entity_types")
            
            # Perform semantic search
            search_results = await self.embedding_service.semantic_search(
                query=query,
                user_id=user_id,
                search_type=search_scope,
                top_k=top_k,
                document_ids=document_ids,
                entity_types=entity_types
            )
            
            # Filter by threshold and format results
            filtered_results = []
            
            for result_type, results in search_results.items():
                for result in results:
                    if result['score'] >= threshold:
                        formatted_result = {
                            "id": result['id'],
                            "content": result['metadata'].get('content', ''),
                            "score": result['score'],
                            "type": result_type,
                            "metadata": result['metadata'],
                            "retrieval_method": "vector_search"
                        }
                        filtered_results.append(formatted_result)
            
            # Sort by score
            filtered_results.sort(key=lambda x: x['score'], reverse=True)
            
            # Calculate execution time
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            # Prepare response
            retrieval_stats = {
                "total_results": len(filtered_results),
                "chunk_results": len(search_results.get("chunks", [])),
                "entity_results": len(search_results.get("entities", [])),
                "threshold_applied": threshold,
                "avg_score": sum(r['score'] for r in filtered_results) / len(filtered_results) if filtered_results else 0
            }
            
            performance_metrics = {
                "execution_time_ms": execution_time,
                "embedding_generation_time_ms": 0,  # Would track separately in production
                "vector_search_time_ms": execution_time,
                "results_processed": len(filtered_results)
            }
            
            # Record decision
            decision_record = self._record_decision(
                decision=f"vector_retrieval_completed",
                reasoning=f"Retrieved {len(filtered_results)} results with avg score {retrieval_stats['avg_score']:.3f}",
                confidence=min(retrieval_stats['avg_score'], 1.0),
                execution_time_ms=execution_time,
                input_data=input_data
            )
            
            return {
                "results": filtered_results[:top_k],  # Limit to requested number
                "retrieval_stats": retrieval_stats,
                "performance_metrics": performance_metrics,
                "agent_decision": decision_record
            }
            
        except Exception as e:
            logger.error(f"Error in vector retrieval: {str(e)}")
            return {
                "results": [],
                "retrieval_stats": {"total_results": 0, "error": str(e)},
                "performance_metrics": {"execution_time_ms": 0},
                "agent_decision": self._record_decision(
                    decision="vector_retrieval_failed",
                    reasoning=f"Retrieval failed: {str(e)}",
                    confidence=0.0,
                    execution_time_ms=0
                )
            }

class GraphRetrieverAgent(BaseAgent):
    """
    Agent specialized in graph-based relational retrieval.
    
    Handles knowledge graph traversal and relationship-based searches:
    - Entity relationships
    - Path finding
    - Neighborhood exploration
    """
    
    def __init__(self):
        super().__init__("GraphRetriever")
        self.kg_service = KnowledgeGraphService()
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform graph-based retrieval.
        
        Args:
            input_data: {
                "query": str,
                "parameters": Dict,
                "user_id": str,
                "entities": List[str]
            }
        
        Returns:
            {
                "results": List[Dict],
                "retrieval_stats": Dict,
                "performance_metrics": Dict
            }
        """
        start_time = datetime.utcnow()
        
        try:
            query = input_data["query"]
            parameters = input_data.get("parameters", {})
            user_id = input_data["user_id"]
            seed_entities = input_data.get("entities", [])
            
            # Extract parameters
            max_depth = parameters.get("max_depth", 3)
            max_results = parameters.get("max_results", 10)
            relation_types = parameters.get("relation_types")
            min_confidence = parameters.get("min_confidence", 0.5)
            
            results = []
            
            # If we have seed entities, perform graph traversal
            if seed_entities:
                for entity_name in seed_entities:
                    # Find entity ID
                    entity_details = await self.kg_service.find_entity_by_name(
                        entity_name, user_id
                    )
                    
                    if entity_details:
                        # Get entity neighborhood
                        neighbors = await self.kg_service.get_entity_neighbors(
                            entity_id=entity_details['id'],
                            user_id=user_id,
                            max_depth=max_depth,
                            relation_types=relation_types
                        )
                        
                        # Format neighbor results
                        for neighbor in neighbors.get('entities', []):
                            result = {
                                "id": neighbor['id'],
                                "content": f"{neighbor['name']}: {neighbor.get('description', '')}",
                                "score": neighbor.get('confidence', 0.8),
                                "type": "entity",
                                "metadata": {
                                    "entity_name": neighbor['name'],
                                    "entity_type": neighbor['type'],
                                    "source_entity": entity_name,
                                    "relationship_path": neighbor.get('path', [])
                                },
                                "retrieval_method": "graph_traversal"
                            }
                            results.append(result)
                        
                        # Add relationship information
                        for relation in neighbors.get('relations', []):
                            result = {
                                "id": relation['id'],
                                "content": f"Relationship: {relation['source']} --[{relation['type']}]--> {relation['target']}",
                                "score": relation.get('confidence', 0.8),
                                "type": "relation",
                                "metadata": {
                                    "relation_type": relation['type'],
                                    "source_entity": relation['source'],
                                    "target_entity": relation['target'],
                                    "description": relation.get('description', '')
                                },
                                "retrieval_method": "graph_traversal"
                            }
                            results.append(result)
            
            else:
                # Perform entity search based on query
                query_entities = await self.kg_service.search_entities_by_query(
                    query=query,
                    user_id=user_id,
                    limit=max_results
                )
                
                for entity in query_entities:
                    result = {
                        "id": entity['id'],
                        "content": f"{entity['name']}: {entity.get('description', '')}",
                        "score": entity.get('relevance_score', 0.7),
                        "type": "entity",
                        "metadata": {
                            "entity_name": entity['name'],
                            "entity_type": entity['type'],
                            "search_method": "entity_search"
                        },
                        "retrieval_method": "graph_search"
                    }
                    results.append(result)
            
            # Filter by confidence and sort
            filtered_results = [r for r in results if r['score'] >= min_confidence]
            filtered_results.sort(key=lambda x: x['score'], reverse=True)
            
            # Calculate execution time
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            # Prepare response
            retrieval_stats = {
                "total_results": len(filtered_results),
                "entity_results": len([r for r in filtered_results if r['type'] == 'entity']),
                "relation_results": len([r for r in filtered_results if r['type'] == 'relation']),
                "max_depth_used": max_depth,
                "seed_entities_count": len(seed_entities),
                "avg_score": sum(r['score'] for r in filtered_results) / len(filtered_results) if filtered_results else 0
            }
            
            performance_metrics = {
                "execution_time_ms": execution_time,
                "graph_queries_executed": len(seed_entities) if seed_entities else 1,
                "results_processed": len(filtered_results)
            }
            
            # Record decision
            decision_record = self._record_decision(
                decision="graph_retrieval_completed",
                reasoning=f"Retrieved {len(filtered_results)} graph results using {max_depth} max depth",
                confidence=min(retrieval_stats['avg_score'], 1.0),
                execution_time_ms=execution_time,
                input_data=input_data
            )
            
            return {
                "results": filtered_results[:max_results],
                "retrieval_stats": retrieval_stats,
                "performance_metrics": performance_metrics,
                "agent_decision": decision_record
            }
            
        except Exception as e:
            logger.error(f"Error in graph retrieval: {str(e)}")
            return {
                "results": [],
                "retrieval_stats": {"total_results": 0, "error": str(e)},
                "performance_metrics": {"execution_time_ms": 0},
                "agent_decision": self._record_decision(
                    decision="graph_retrieval_failed",
                    reasoning=f"Graph retrieval failed: {str(e)}",
                    confidence=0.0,
                    execution_time_ms=0
                )
            }

class HybridRetrieverAgent(BaseAgent):
    """
    Agent that orchestrates both vector and graph retrieval.
    
    Combines results from multiple retrieval methods and handles
    coordination between vector and graph searches.
    """
    
    def __init__(self):
        super().__init__("HybridRetriever")
        self.vector_agent = VectorRetrieverAgent()
        self.graph_agent = GraphRetrieverAgent()
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform hybrid retrieval using both vector and graph methods.
        
        Args:
            input_data: {
                "query": str,
                "parameters": Dict,
                "user_id": str,
                "strategy": str
            }
        
        Returns:
            {
                "results": List[Dict],
                "retrieval_stats": Dict,
                "performance_metrics": Dict
            }
        """
        start_time = datetime.utcnow()
        
        try:
            strategy = input_data.get("strategy", "parallel")
            parameters = input_data.get("parameters", {})
            
            # Split parameters for each retrieval method
            vector_params = {
                "top_k": parameters.get("vector_top_k", 10),
                "threshold": parameters.get("vector_threshold", 0.7),
                "document_ids": parameters.get("document_ids"),
                "entity_types": parameters.get("entity_types")
            }
            
            graph_params = {
                "max_depth": parameters.get("graph_depth", 3),
                "max_results": parameters.get("graph_max_results", 10),
                "relation_types": parameters.get("relation_types"),
                "min_confidence": parameters.get("graph_min_confidence", 0.5)
            }
            
            # Prepare input for agents
            vector_input = {
                **input_data,
                "parameters": vector_params,
                "search_scope": "both"
            }
            
            graph_input = {
                **input_data,
                "parameters": graph_params,
                "entities": await self._extract_entities_from_query(input_data["query"])
            }
            
            if strategy == "parallel":
                # Run both retrievers in parallel
                vector_task = asyncio.create_task(self.vector_agent.process(vector_input))
                graph_task = asyncio.create_task(self.graph_agent.process(graph_input))
                
                vector_results, graph_results = await asyncio.gather(
                    vector_task, graph_task, return_exceptions=True
                )
                
            elif strategy == "sequential":
                # Run vector first, then use results to inform graph search
                vector_results = await self.vector_agent.process(vector_input)
                
                # Extract entities from vector results for graph search
                if vector_results.get("results"):
                    entities = self._extract_entities_from_results(vector_results["results"])
                    graph_input["entities"].extend(entities)
                
                graph_results = await self.graph_agent.process(graph_input)
                
            else:  # adaptive
                # Start with vector search, then decide if graph search is needed
                vector_results = await self.vector_agent.process(vector_input)
                
                # Determine if graph search is needed based on vector results
                needs_graph = self._should_perform_graph_search(vector_results, input_data["query"])
                
                if needs_graph:
                    entities = self._extract_entities_from_results(vector_results["results"])
                    graph_input["entities"].extend(entities)
                    graph_results = await self.graph_agent.process(graph_input)
                else:
                    graph_results = {"results": [], "retrieval_stats": {}, "performance_metrics": {}}
            
            # Handle exceptions
            if isinstance(vector_results, Exception):
                logger.error(f"Vector retrieval failed: {vector_results}")
                vector_results = {"results": [], "retrieval_stats": {}, "performance_metrics": {}}
            
            if isinstance(graph_results, Exception):
                logger.error(f"Graph retrieval failed: {graph_results}")
                graph_results = {"results": [], "retrieval_stats": {}, "performance_metrics": {}}
            
            # Combine and deduplicate results
            combined_results = self._combine_results(
                vector_results.get("results", []),
                graph_results.get("results", []),
                parameters.get("fusion_strategy", "weighted_average")
            )
            
            # Calculate execution time
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            # Prepare combined stats
            retrieval_stats = {
                "total_results": len(combined_results),
                "vector_results": len(vector_results.get("results", [])),
                "graph_results": len(graph_results.get("results", [])),
                "fusion_strategy": parameters.get("fusion_strategy", "weighted_average"),
                "strategy_used": strategy
            }
            
            performance_metrics = {
                "execution_time_ms": execution_time,
                "vector_time_ms": vector_results.get("performance_metrics", {}).get("execution_time_ms", 0),
                "graph_time_ms": graph_results.get("performance_metrics", {}).get("execution_time_ms", 0),
                "parallel_efficiency": strategy == "parallel"
            }
            
            # Record decision
            decision_record = self._record_decision(
                decision=f"hybrid_{strategy}_retrieval",
                reasoning=f"Combined {retrieval_stats['vector_results']} vector + {retrieval_stats['graph_results']} graph results using {strategy} strategy",
                confidence=0.8,
                execution_time_ms=execution_time,
                input_data=input_data
            )
            
            return {
                "results": combined_results,
                "retrieval_stats": retrieval_stats,
                "performance_metrics": performance_metrics,
                "agent_decision": decision_record,
                "component_results": {
                    "vector": vector_results,
                    "graph": graph_results
                }
            }
            
        except Exception as e:
            logger.error(f"Error in hybrid retrieval: {str(e)}")
            return {
                "results": [],
                "retrieval_stats": {"total_results": 0, "error": str(e)},
                "performance_metrics": {"execution_time_ms": 0},
                "agent_decision": self._record_decision(
                    decision="hybrid_retrieval_failed",
                    reasoning=f"Hybrid retrieval failed: {str(e)}",
                    confidence=0.0,
                    execution_time_ms=0
                )
            }
    
    async def _extract_entities_from_query(self, query: str) -> List[str]:
        """Extract potential entity names from query using simple NLP"""
        # This is a simplified implementation
        # In production, you might use NER models or LLM-based extraction
        
        # Basic entity extraction (proper nouns, capitalized words)
        import re
        
        # Find capitalized words that might be entities
        potential_entities = re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b', query)
        
        # Remove common words that aren't entities
        stop_words = {'The', 'This', 'That', 'What', 'Where', 'When', 'How', 'Why', 'Who'}
        entities = [entity for entity in potential_entities if entity not in stop_words]
        
        return entities[:5]  # Limit to first 5 potential entities
    
    def _extract_entities_from_results(self, results: List[Dict[str, Any]]) -> List[str]:
        """Extract entity names from retrieval results"""
        entities = []
        
        for result in results:
            if result.get('type') == 'entity':
                entity_name = result.get('metadata', {}).get('entity_name')
                if entity_name:
                    entities.append(entity_name)
        
        return list(set(entities))  # Remove duplicates
    
    def _should_perform_graph_search(self, vector_results: Dict[str, Any], query: str) -> bool:
        """Determine if graph search is needed based on vector results"""
        
        # Perform graph search if:
        # 1. Vector results are low quality (low average score)
        # 2. Query contains relationship keywords
        # 3. Vector results contain many entities
        
        vector_avg_score = vector_results.get("retrieval_stats", {}).get("avg_score", 0)
        relationship_keywords = ['related', 'connected', 'relationship', 'between', 'linked', 'associated']
        
        # Check for relationship keywords in query
        has_relationship_keywords = any(keyword in query.lower() for keyword in relationship_keywords)
        
        # Check if vector results are low quality
        low_quality_results = vector_avg_score < 0.6
        
        # Check if we have entities in results
        entity_results = len([r for r in vector_results.get("results", []) if r.get('type') == 'entity'])
        has_entities = entity_results > 0
        
        return has_relationship_keywords or low_quality_results or has_entities
    
    def _combine_results(
        self, 
        vector_results: List[Dict[str, Any]], 
        graph_results: List[Dict[str, Any]],
        fusion_strategy: str = "weighted_average"
    ) -> List[Dict[str, Any]]:
        """Combine and deduplicate results from different retrievers"""
        
        combined = []
        seen_ids = set()
        
        # Combine results with deduplication
        all_results = vector_results + graph_results
        
        for result in all_results:
            result_id = result.get('id')
            
            if result_id not in seen_ids:
                seen_ids.add(result_id)
                combined.append(result)
            else:
                # Find existing result and combine scores
                for existing in combined:
                    if existing.get('id') == result_id:
                        if fusion_strategy == "weighted_average":
                            # Weight vector results slightly higher
                            vector_weight = 0.6 if result.get('retrieval_method', '').startswith('vector') else 0.4
                            graph_weight = 0.4 if result.get('retrieval_method', '').startswith('graph') else 0.6
                            
                            existing['score'] = (existing['score'] + result['score']) / 2
                        elif fusion_strategy == "max_score":
                            existing['score'] = max(existing['score'], result['score'])
                        break
        
        # Sort by final score
        combined.sort(key=lambda x: x['score'], reverse=True)
        
        return combined

# Export all retriever agents
__all__ = ['VectorRetrieverAgent', 'GraphRetrieverAgent', 'HybridRetrieverAgent']