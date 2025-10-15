import asyncio
import logging
from typing import Dict, Any, List, Optional
from abc import ABC, abstractmethod
from datetime import datetime

import openai
from app.utils.config import settings

logger = logging.getLogger(__name__)

class BaseAgent(ABC):
    """
    Base class for all agents in the system.
    
    Provides common functionality like LLM interaction,
    decision tracking, and error handling.
    """
    
    def __init__(self, name: str, model: str = None):
        self.name = name
        self.model = model or settings.OPENAI_MODEL
        self.openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.decision_history = []
    
    @abstractmethod
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process input and return decision/result"""
        pass
    
    async def _call_llm(
        self, 
        messages: List[Dict[str, str]], 
        temperature: float = 0.1,
        max_tokens: int = 1000
    ) -> str:
        """Call LLM with standard error handling"""
        try:
            response = await self.openai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"Error calling LLM in {self.name}: {str(e)}")
            raise
    
    def _record_decision(
        self, 
        decision: str, 
        reasoning: str, 
        confidence: float,
        execution_time_ms: int,
        input_data: Dict[str, Any] = None
    ):
        """Record agent decision for tracking"""
        decision_record = {
            "agent_name": self.name,
            "decision": decision,
            "reasoning": reasoning,
            "confidence": confidence,
            "execution_time_ms": execution_time_ms,
            "timestamp": datetime.utcnow().isoformat(),
            "input_summary": str(input_data)[:200] if input_data else None
        }
        
        self.decision_history.append(decision_record)
        logger.debug(f"Agent {self.name} decision: {decision} (confidence: {confidence})")
        
        return decision_record

class QueryClassifierAgent(BaseAgent):
    """
    Agent responsible for classifying incoming queries.
    
    Determines the query type and best retrieval strategy:
    - Semantic: Requires vector/embedding search
    - Relational: Requires graph traversal
    - Hybrid: Requires both approaches
    """
    
    def __init__(self):
        super().__init__("QueryClassifier")
        self.classification_prompt = self._build_classification_prompt()
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Classify query and determine retrieval strategy.
        
        Args:
            input_data: {"query": str, "context": Dict}
        
        Returns:
            {
                "query_type": str,
                "retrieval_strategy": str,
                "confidence": float,
                "reasoning": str,
                "suggested_parameters": Dict
            }
        """
        start_time = datetime.utcnow()
        
        try:
            query = input_data["query"]
            context = input_data.get("context", {})
            
            # Prepare classification messages
            messages = [
                {"role": "system", "content": self.classification_prompt},
                {
                    "role": "user", 
                    "content": f"Query: {query}\nContext: {context}\n\nClassify this query and recommend retrieval strategy."
                }
            ]
            
            # Get LLM classification
            response = await self._call_llm(messages, temperature=0.1)
            
            # Parse response (expecting JSON format)
            import json
            classification = json.loads(response)
            
            # Calculate execution time
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            # Record decision
            decision_record = self._record_decision(
                decision=classification["query_type"],
                reasoning=classification["reasoning"],
                confidence=classification["confidence"],
                execution_time_ms=execution_time,
                input_data=input_data
            )
            
            return {
                **classification,
                "agent_decision": decision_record
            }
            
        except Exception as e:
            logger.error(f"Error in query classification: {str(e)}")
            
            # Fallback classification
            return {
                "query_type": "hybrid",
                "retrieval_strategy": "adaptive",
                "confidence": 0.5,
                "reasoning": f"Classification failed, using safe fallback: {str(e)}",
                "suggested_parameters": {},
                "agent_decision": self._record_decision(
                    decision="hybrid",
                    reasoning=f"Fallback due to error: {str(e)}",
                    confidence=0.5,
                    execution_time_ms=0
                )
            }
    
    def _build_classification_prompt(self) -> str:
        """Build the system prompt for query classification"""
        return """
        You are an expert query classifier for a knowledge graph RAG system. Your task is to analyze user queries and determine the best retrieval strategy.

        Query Types:
        1. SEMANTIC: Queries asking about concepts, meanings, similar content, or requiring understanding of text semantics
           - Examples: "What is machine learning?", "Find documents about AI ethics", "Similar concepts to neural networks"
        
        2. RELATIONAL: Queries asking about relationships, connections, or requiring graph traversal
           - Examples: "How is X related to Y?", "Find all companies connected to person Z", "What are the dependencies between these entities?"
        
        3. HYBRID: Queries requiring both semantic understanding and relationship analysis
           - Examples: "Find all AI companies and their research topics", "What are the connections between climate change and economic policies?"

        Retrieval Strategies:
        - vector_search: Use embedding/vector similarity search
        - graph_traversal: Use knowledge graph relationship traversal
        - hybrid: Combine both vector search and graph traversal
        - adaptive: Let the system decide dynamically based on results

        Return your analysis as JSON with this structure:
        {
            "query_type": "semantic|relational|hybrid",
            "retrieval_strategy": "vector_search|graph_traversal|hybrid|adaptive",
            "confidence": 0.9,
            "reasoning": "Clear explanation of your classification",
            "suggested_parameters": {
                "max_results": 10,
                "similarity_threshold": 0.7,
                "max_graph_depth": 3,
                "entity_types": ["Person", "Company"],
                "include_relations": ["works_for", "partner_of"]
            }
        }

        Consider the query complexity, entity mentions, relationship indicators, and semantic requirements.
        """

class QueryPlannerAgent(BaseAgent):
    """
    Agent responsible for creating detailed execution plans for queries.
    
    Takes classified queries and creates step-by-step execution plans
    including resource allocation and optimization strategies.
    """
    
    def __init__(self):
        super().__init__("QueryPlanner")
        self.planning_prompt = self._build_planning_prompt()
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create detailed execution plan for the query.
        
        Args:
            input_data: {
                "query": str,
                "classification": Dict,
                "available_resources": Dict,
                "context": Dict
            }
        
        Returns:
            {
                "execution_plan": List[Dict],
                "estimated_time_ms": int,
                "resource_requirements": Dict,
                "optimization_strategy": str,
                "fallback_plans": List[Dict]
            }
        """
        start_time = datetime.utcnow()
        
        try:
            query = input_data["query"]
            classification = input_data["classification"]
            available_resources = input_data.get("available_resources", {})
            context = input_data.get("context", {})
            
            # Prepare planning messages
            planning_context = {
                "query": query,
                "query_type": classification["query_type"],
                "retrieval_strategy": classification["retrieval_strategy"],
                "suggested_parameters": classification.get("suggested_parameters", {}),
                "available_resources": available_resources,
                "context": context
            }
            
            messages = [
                {"role": "system", "content": self.planning_prompt},
                {
                    "role": "user",
                    "content": f"Create execution plan for: {json.dumps(planning_context, indent=2)}"
                }
            ]
            
            # Get LLM planning
            response = await self._call_llm(messages, temperature=0.2, max_tokens=1500)
            
            # Parse response
            import json
            plan = json.loads(response)
            
            # Calculate execution time
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            # Record decision
            decision_record = self._record_decision(
                decision=plan["optimization_strategy"],
                reasoning=f"Planned {len(plan['execution_plan'])} steps with {plan['optimization_strategy']} strategy",
                confidence=0.8,
                execution_time_ms=execution_time,
                input_data=input_data
            )
            
            return {
                **plan,
                "agent_decision": decision_record
            }
            
        except Exception as e:
            logger.error(f"Error in query planning: {str(e)}")
            
            # Fallback plan
            fallback_plan = self._create_fallback_plan(input_data)
            return {
                **fallback_plan,
                "agent_decision": self._record_decision(
                    decision="fallback",
                    reasoning=f"Using fallback plan due to error: {str(e)}",
                    confidence=0.6,
                    execution_time_ms=0
                )
            }
    
    def _build_planning_prompt(self) -> str:
        """Build system prompt for query planning"""
        return """
        You are an expert query execution planner for a knowledge graph RAG system. Create detailed, optimized execution plans.

        Your task is to analyze the query classification and create a step-by-step execution plan that efficiently retrieves and processes information.

        Available Operations:
        1. vector_search: Semantic similarity search using embeddings
        2. graph_traversal: Navigate knowledge graph relationships
        3. entity_extraction: Extract entities from query
        4. result_fusion: Combine results from multiple sources
        5. result_ranking: Rank and score results
        6. context_expansion: Expand context using related entities
        7. answer_generation: Generate final answer using LLM

        Consider:
        - Query complexity and requirements
        - Available resources and constraints
        - Performance optimization opportunities
        - Error handling and fallback strategies
        - Result quality vs. speed trade-offs

        Return execution plan as JSON:
        {
            "execution_plan": [
                {
                    "step": 1,
                    "operation": "entity_extraction",
                    "parameters": {"max_entities": 5},
                    "estimated_time_ms": 200,
                    "dependencies": [],
                    "parallel_with": []
                },
                {
                    "step": 2,
                    "operation": "vector_search",
                    "parameters": {"top_k": 10, "threshold": 0.7},
                    "estimated_time_ms": 500,
                    "dependencies": [1],
                    "parallel_with": [3]
                }
            ],
            "estimated_time_ms": 2000,
            "resource_requirements": {
                "vector_db_calls": 2,
                "graph_db_calls": 3,
                "llm_calls": 1,
                "memory_mb": 100
            },
            "optimization_strategy": "parallel_execution|sequential|adaptive",
            "fallback_plans": [
                {
                    "condition": "vector_search_timeout",
                    "alternative": "graph_only_search"
                }
            ]
        }
        """
    
    def _create_fallback_plan(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a simple fallback execution plan"""
        return {
            "execution_plan": [
                {
                    "step": 1,
                    "operation": "vector_search",
                    "parameters": {"top_k": 10, "threshold": 0.6},
                    "estimated_time_ms": 500,
                    "dependencies": [],
                    "parallel_with": []
                },
                {
                    "step": 2,
                    "operation": "result_ranking",
                    "parameters": {"ranking_method": "similarity"},
                    "estimated_time_ms": 100,
                    "dependencies": [1],
                    "parallel_with": []
                },
                {
                    "step": 3,
                    "operation": "answer_generation",
                    "parameters": {"max_tokens": 500},
                    "estimated_time_ms": 1000,
                    "dependencies": [2],
                    "parallel_with": []
                }
            ],
            "estimated_time_ms": 1600,
            "resource_requirements": {
                "vector_db_calls": 1,
                "graph_db_calls": 0,
                "llm_calls": 1,
                "memory_mb": 50
            },
            "optimization_strategy": "sequential",
            "fallback_plans": []
        }

# Export agent classes
__all__ = ['BaseAgent', 'QueryClassifierAgent', 'QueryPlannerAgent']