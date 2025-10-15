"""
Agentic Retrieval Service - Orchestrates multi-agent query processing.

This service coordinates:
1. Query Classification Agent - Determines query type and strategy
2. Query Planning Agent - Creates execution plan
3. Retrieval Agents - Execute vector and graph searches
4. Response Generation - Synthesizes final answer with provenance
"""

import asyncio
import logging
from typing import List, Optional, Dict, Any, AsyncGenerator
from datetime import datetime
import json

from app.services.database import get_postgres_session, get_neo4j_session, get_redis_client
from app.models.query import QueryRequest, QueryResponse, QueryType
from app.services.knowledge_graph import KnowledgeGraphService
from app.services.vector_search import VectorSearchService

# Import agents
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
from agents.classifier_agent import QueryClassifierAgent
from agents.retriever_agent import RetrievalAgent

logger = logging.getLogger(__name__)

class AgenticRetrievalService:
    """Main service orchestrating agentic retrieval pipeline"""
    
    def __init__(self):
        self.classifier_agent = QueryClassifierAgent()
        self.retrieval_agent = RetrievalAgent()
        self.kg_service = KnowledgeGraphService()
        self.vector_service = VectorSearchService()
    
    async def query(
        self,
        query: str,
        user_id: str,
        ontology_id: Optional[str] = None,
        document_ids: Optional[List[str]] = None,
        query_type: Optional[QueryType] = None,
        max_results: int = 10,
        include_provenance: bool = True
    ) -> QueryResponse:
        """Execute complete agentic retrieval pipeline"""
        
        start_time = datetime.utcnow()
        query_id = f"query_{int(start_time.timestamp())}"
        
        try:
            # Step 1: Query Classification (if not provided)
            if query_type is None:
                classification_result = await self.classifier_agent.classify_query(query)
                query_type = classification_result["query_type"]
                reasoning = classification_result["reasoning"]
                logger.info(f"Query classified as: {query_type}")
            else:
                reasoning = f"Query type manually specified as: {query_type}"
            
            # Step 2: Create retrieval plan
            retrieval_plan = await self._create_retrieval_plan(
                query, query_type, ontology_id, document_ids
            )
            
            # Step 3: Execute retrieval
            retrieval_results = await self._execute_retrieval(
                query, retrieval_plan, user_id, max_results
            )
            
            # Step 4: Generate response
            response_text = await self._generate_response(
                query, retrieval_results, query_type
            )
            
            # Step 5: Log query
            await self._log_query(
                query_id, query, response_text, user_id, 
                start_time, query_type, retrieval_results
            )
            
            # Build response
            response = QueryResponse(
                query_id=query_id,
                query=query,
                response=response_text,
                query_type=query_type,
                results=retrieval_results["results"],
                provenance=retrieval_results["provenance"] if include_provenance else None,
                reasoning_trace=[reasoning] + retrieval_results.get("reasoning", []),
                response_time_ms=int((datetime.utcnow() - start_time).total_seconds() * 1000),
                metadata={
                    "retrieval_plan": retrieval_plan,
                    "total_sources": len(retrieval_results["results"]),
                    "confidence_score": retrieval_results.get("confidence", 0.8)
                }
            )
            
            return response
            
        except Exception as e:
            logger.error(f"Error in agentic retrieval: {str(e)}")
            # Log failed query
            await self._log_query(
                query_id, query, None, user_id, start_time, 
                query_type, None, error=str(e)
            )
            raise
    
    async def stream_query(
        self,
        query: str,
        user_id: str,
        ontology_id: Optional[str] = None,
        document_ids: Optional[List[str]] = None,
        query_type: Optional[QueryType] = None,
        max_results: int = 10,
        include_provenance: bool = True
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream query processing for real-time feedback"""
        
        start_time = datetime.utcnow()
        query_id = f"stream_{int(start_time.timestamp())}"
        
        try:
            # Emit classification step
            yield {
                "type": "classification",
                "message": "Analyzing query type and planning retrieval strategy..."
            }
            
            # Step 1: Query Classification
            if query_type is None:
                classification_result = await self.classifier_agent.classify_query(query)
                query_type = classification_result["query_type"]
                reasoning = classification_result["reasoning"]
            else:
                reasoning = f"Query type manually specified as: {query_type}"
            
            yield {
                "type": "classification_complete",
                "query_type": query_type.value if query_type else "unknown",
                "reasoning": reasoning
            }
            
            # Step 2: Create retrieval plan
            yield {
                "type": "planning",
                "message": "Creating retrieval execution plan..."
            }
            
            retrieval_plan = await self._create_retrieval_plan(
                query, query_type, ontology_id, document_ids
            )
            
            yield {
                "type": "planning_complete",
                "plan": retrieval_plan
            }
            
            # Step 3: Execute retrieval with progress updates
            yield {
                "type": "retrieval_start",
                "message": "Searching knowledge graph and vector index..."
            }
            
            retrieval_results = await self._execute_retrieval_with_progress(
                query, retrieval_plan, user_id, max_results
            )
            
            # Yield retrieval progress
            async for progress in retrieval_results:
                if progress["type"] == "retrieval_progress":
                    yield progress
                elif progress["type"] == "retrieval_complete":
                    final_results = progress["results"]
                    break
            
            yield {
                "type": "generation_start",
                "message": "Generating response from retrieved context..."
            }
            
            # Step 4: Stream response generation
            async for chunk in self._stream_response_generation(
                query, final_results, query_type
            ):
                yield chunk
            
            # Final provenance and metadata
            if include_provenance:
                yield {
                    "type": "provenance",
                    "provenance": final_results["provenance"],
                    "metadata": {
                        "total_sources": len(final_results["results"]),
                        "confidence_score": final_results.get("confidence", 0.8),
                        "response_time_ms": int((datetime.utcnow() - start_time).total_seconds() * 1000)
                    }
                }
            
        except Exception as e:
            logger.error(f"Error in streaming query: {str(e)}")
            yield {
                "type": "error",
                "error": str(e)
            }
    
    async def _create_retrieval_plan(
        self, 
        query: str, 
        query_type: QueryType, 
        ontology_id: Optional[str],
        document_ids: Optional[List[str]]
    ) -> Dict[str, Any]:
        """Create execution plan based on query type and context"""
        
        plan = {
            "query_type": query_type.value if query_type else "hybrid",
            "strategies": [],
            "filters": {}
        }
        
        # Add filters
        if ontology_id:
            plan["filters"]["ontology_id"] = ontology_id
        if document_ids:
            plan["filters"]["document_ids"] = document_ids
        
        # Determine retrieval strategies based on query type
        if query_type == QueryType.SEMANTIC:
            plan["strategies"] = ["vector_search", "semantic_expansion"]
        elif query_type == QueryType.RELATIONAL:
            plan["strategies"] = ["graph_traversal", "relationship_search"]
        elif query_type == QueryType.FACTUAL:
            plan["strategies"] = ["entity_search", "direct_lookup"]
        else:  # HYBRID or unknown
            plan["strategies"] = ["vector_search", "graph_traversal", "hybrid_fusion"]
        
        return plan
    
    async def _execute_retrieval(
        self,
        query: str,
        plan: Dict[str, Any],
        user_id: str,
        max_results: int
    ) -> Dict[str, Any]:
        """Execute retrieval based on the plan"""
        
        results = []
        provenance = []
        reasoning = []
        
        # Execute each strategy in the plan
        for strategy in plan["strategies"]:
            if strategy == "vector_search":
                vector_results = await self.vector_service.search(
                    query=query,
                    filters=plan["filters"],
                    top_k=max_results
                )
                results.extend(vector_results)
                provenance.append({
                    "source": "vector_search",
                    "results_count": len(vector_results)
                })
            
            elif strategy == "graph_traversal":
                graph_results = await self.kg_service.graph_search(
                    query=query,
                    filters=plan["filters"],
                    max_depth=3,
                    top_k=max_results
                )
                results.extend(graph_results)
                provenance.append({
                    "source": "graph_traversal", 
                    "results_count": len(graph_results)
                })
            
            elif strategy == "entity_search":
                entity_results = await self.kg_service.entity_search(
                    query=query,
                    filters=plan["filters"],
                    top_k=max_results
                )
                results.extend(entity_results)
                provenance.append({
                    "source": "entity_search",
                    "results_count": len(entity_results)
                })
        
        # Deduplicate and rank results
        final_results = await self._rank_and_deduplicate(results, query, max_results)
        
        return {
            "results": final_results,
            "provenance": provenance,
            "reasoning": reasoning,
            "confidence": self._calculate_confidence(final_results)
        }
    
    async def _execute_retrieval_with_progress(
        self,
        query: str,
        plan: Dict[str, Any],
        user_id: str,
        max_results: int
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Execute retrieval with progress updates"""
        
        results = []
        provenance = []
        total_strategies = len(plan["strategies"])
        
        for i, strategy in enumerate(plan["strategies"]):
            yield {
                "type": "retrieval_progress",
                "strategy": strategy,
                "progress": i / total_strategies,
                "message": f"Executing {strategy}..."
            }
            
            # Execute strategy (simplified for demo)
            if strategy == "vector_search":
                strategy_results = await self.vector_service.search(
                    query=query, filters=plan["filters"], top_k=max_results
                )
            elif strategy == "graph_traversal":
                strategy_results = await self.kg_service.graph_search(
                    query=query, filters=plan["filters"], max_depth=3, top_k=max_results
                )
            else:
                strategy_results = []
            
            results.extend(strategy_results)
            provenance.append({
                "source": strategy,
                "results_count": len(strategy_results)
            })
        
        # Final processing
        final_results = await self._rank_and_deduplicate(results, query, max_results)
        
        yield {
            "type": "retrieval_complete",
            "results": {
                "results": final_results,
                "provenance": provenance,
                "confidence": self._calculate_confidence(final_results)
            }
        }
    
    async def _stream_response_generation(
        self,
        query: str,
        retrieval_results: Dict[str, Any],
        query_type: QueryType
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream response generation"""
        
        # For demo, we'll simulate streaming
        response_chunks = [
            "Based on the retrieved information, ",
            "I can provide the following answer: ",
            "The knowledge graph contains relevant entities and relationships ",
            "that help answer your question about ",
            f'"{query}". ',
            "The evidence suggests... "
        ]
        
        full_response = ""
        for chunk in response_chunks:
            full_response += chunk
            yield {
                "type": "response_chunk",
                "chunk": chunk,
                "full_response": full_response
            }
            await asyncio.sleep(0.1)  # Simulate streaming delay
        
        yield {
            "type": "response_complete",
            "response": full_response
        }
    
    async def _generate_response(
        self,
        query: str,
        retrieval_results: Dict[str, Any],
        query_type: QueryType
    ) -> str:
        """Generate final response from retrieved context"""
        
        # For demo purposes, create a simple response
        # In production, this would use an LLM
        
        results = retrieval_results.get("results", [])
        if not results:
            return "I couldn't find relevant information to answer your question."
        
        response = f"Based on the knowledge graph analysis, I found {len(results)} relevant sources. "
        
        # Add some content from top results
        for i, result in enumerate(results[:3]):
            content = result.get("content", result.get("text", ""))
            if content:
                response += f"Source {i+1}: {content[:200]}... "
        
        return response
    
    async def _rank_and_deduplicate(
        self,
        results: List[Dict[str, Any]],
        query: str,
        max_results: int
    ) -> List[Dict[str, Any]]:
        """Rank and deduplicate retrieval results"""
        
        # Simple deduplication by content similarity
        seen_content = set()
        unique_results = []
        
        for result in results:
            content = result.get("content", result.get("text", ""))
            content_hash = hash(content[:100])  # Simple hash for dedup
            
            if content_hash not in seen_content:
                seen_content.add(content_hash)
                unique_results.append(result)
        
        # Sort by relevance score (if available)
        unique_results.sort(
            key=lambda x: x.get("score", x.get("relevance", 0)), 
            reverse=True
        )
        
        return unique_results[:max_results]
    
    def _calculate_confidence(self, results: List[Dict[str, Any]]) -> float:
        """Calculate confidence score for results"""
        if not results:
            return 0.0
        
        # Average of result scores
        scores = [r.get("score", r.get("relevance", 0.5)) for r in results]
        return sum(scores) / len(scores) if scores else 0.5
    
    async def _log_query(
        self,
        query_id: str,
        query: str,
        response: Optional[str],
        user_id: str,
        start_time: datetime,
        query_type: Optional[QueryType] = None,
        retrieval_results: Optional[Dict] = None,
        error: Optional[str] = None
    ):
        """Log query to database"""
        try:
            async with get_postgres_session() as session:
                from app.services.database import QueryLog
                
                response_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
                
                log_entry = QueryLog(
                    query_text=query,
                    query_type=query_type.value if query_type else None,
                    response_text=response,
                    response_time_ms=response_time,
                    success=error is None,
                    error_message=error,
                    metadata={
                        "query_id": query_id,
                        "user_id": user_id,
                        "retrieval_results": retrieval_results
                    }
                )
                
                session.add(log_entry)
                await session.commit()
        
        except Exception as e:
            logger.error(f"Failed to log query: {e}")
    
    async def get_query_history(
        self,
        user_id: str,
        skip: int = 0,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get user's query history"""
        try:
            async with get_postgres_session() as session:
                from app.services.database import QueryLog
                from sqlalchemy import select
                
                stmt = select(QueryLog).where(
                    QueryLog.metadata["user_id"].astext == user_id
                ).order_by(QueryLog.created_at.desc()).offset(skip).limit(limit)
                
                result = await session.execute(stmt)
                logs = result.scalars().all()
                
                return [
                    {
                        "id": log.id,
                        "query": log.query_text,
                        "response": log.response_text,
                        "query_type": log.query_type,
                        "success": log.success,
                        "response_time_ms": log.response_time_ms,
                        "created_at": log.created_at.isoformat()
                    }
                    for log in logs
                ]
        
        except Exception as e:
            logger.error(f"Failed to get query history: {e}")
            return []
    
    async def get_query_suggestions(
        self,
        query_prefix: str,
        user_id: str,
        ontology_id: Optional[str] = None,
        document_ids: Optional[List[str]] = None
    ) -> List[str]:
        """Get query suggestions based on graph content"""
        
        # Simple implementation - in production, use more sophisticated NLP
        suggestions = [
            f"What is {query_prefix}?",
            f"How does {query_prefix} relate to other concepts?",
            f"Tell me more about {query_prefix}",
            f"What are the properties of {query_prefix}?",
            f"Show me examples of {query_prefix}"
        ]
        
        return suggestions[:5]
    
    async def record_query_feedback(
        self,
        query_id: str,
        user_id: str,
        rating: int,
        feedback: Optional[str] = None
    ):
        """Record user feedback on query results"""
        try:
            redis_client = await get_redis_client()
            feedback_data = {
                "query_id": query_id,
                "user_id": user_id,
                "rating": rating,
                "feedback": feedback,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            await redis_client.hset(
                f"feedback:{query_id}",
                mapping=feedback_data
            )
            
        except Exception as e:
            logger.error(f"Failed to record feedback: {e}")
    
    async def get_query_analytics(
        self,
        user_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get query analytics and usage statistics"""
        
        # Mock analytics data
        return {
            "total_queries": 150,
            "successful_queries": 142,
            "average_response_time_ms": 2340,
            "query_types": {
                "semantic": 45,
                "relational": 38,
                "factual": 42,
                "hybrid": 25
            },
            "top_entities": [
                {"name": "AI", "count": 23},
                {"name": "Machine Learning", "count": 18},
                {"name": "Data Science", "count": 15}
            ]
        }