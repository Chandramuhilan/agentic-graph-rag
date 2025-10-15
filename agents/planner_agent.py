"""
Planner Agent - Creates execution plans for complex queries.

This agent analyzes queries and creates detailed execution plans that coordinate
multiple retrieval strategies and data sources.
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import json

from agents.classifier_agent import BaseAgent
from app.utils.config import settings

logger = logging.getLogger(__name__)

class QueryPlannerAgent(BaseAgent):
    """
    Agent responsible for creating execution plans for complex queries.
    
    Analyzes query complexity and creates step-by-step execution plans that:
    - Break down complex queries into sub-queries
    - Determine optimal retrieval strategies
    - Plan multi-hop reasoning paths
    - Coordinate between vector and graph search
    """
    
    def __init__(self):
        super().__init__("QueryPlanner")
        self.planning_prompt = self._build_planning_prompt()
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create execution plan for a query.
        
        Args:
            input_data: {
                "query": str,
                "query_type": str,
                "context": Dict,
                "available_resources": Dict
            }
        
        Returns:
            {
                "execution_plan": Dict,
                "estimated_complexity": str,
                "confidence": float,
                "reasoning": str,
                "fallback_plan": Dict
            }
        """
        start_time = datetime.utcnow()
        
        try:
            query = input_data["query"]
            query_type = input_data.get("query_type", "hybrid")
            context = input_data.get("context", {})
            resources = input_data.get("available_resources", {})
            
            # Analyze query complexity
            complexity_analysis = await self._analyze_query_complexity(query, context)
            
            # Create execution plan based on complexity and query type
            execution_plan = await self._create_execution_plan(
                query, query_type, complexity_analysis, resources
            )
            
            # Create fallback plan
            fallback_plan = await self._create_fallback_plan(query, query_type)
            
            # Calculate execution time
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            # Record decision
            decision_record = self._record_decision(
                decision=f"plan_created_{complexity_analysis['complexity']}",
                reasoning=execution_plan['reasoning'],
                confidence=execution_plan['confidence'],
                execution_time_ms=execution_time,
                input_data=input_data
            )
            
            return {
                "execution_plan": execution_plan,
                "estimated_complexity": complexity_analysis['complexity'],
                "confidence": execution_plan['confidence'],
                "reasoning": execution_plan['reasoning'],
                "fallback_plan": fallback_plan,
                "complexity_analysis": complexity_analysis,
                "agent_decision": decision_record
            }
            
        except Exception as e:
            logger.error(f"Error in query planning: {str(e)}")
            
            # Return simple fallback plan
            return {
                "execution_plan": self._simple_fallback_plan(input_data.get("query", "")),
                "estimated_complexity": "unknown",
                "confidence": 0.5,
                "reasoning": f"Error in planning, using fallback: {str(e)}",
                "fallback_plan": self._simple_fallback_plan(input_data.get("query", "")),
                "error": str(e)
            }
    
    async def _analyze_query_complexity(
        self, 
        query: str, 
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze query to determine complexity level"""
        
        try:
            analysis_prompt = f"""
            Analyze the following query and determine its complexity level and characteristics:
            
            Query: "{query}"
            Context: {json.dumps(context, indent=2)}
            
            Consider these factors:
            1. Number of entities mentioned
            2. Number of relationships implied
            3. Temporal aspects (time-based queries)
            4. Aggregation requirements
            5. Multi-hop reasoning needs
            6. Ambiguity level
            
            Return a JSON response with:
            {{
                "complexity": "simple|moderate|complex|very_complex",
                "entity_count": number,
                "relationship_count": number,
                "requires_aggregation": boolean,
                "requires_multi_hop": boolean,
                "temporal_aspects": boolean,
                "ambiguity_level": "low|medium|high",
                "key_entities": ["entity1", "entity2"],
                "key_relationships": ["relationship1", "relationship2"],
                "reasoning": "explanation of complexity assessment"
            }}
            """
            
            messages = [
                {"role": "system", "content": "You are an expert query analyzer. Return only valid JSON."},
                {"role": "user", "content": analysis_prompt}
            ]
            
            response = await self._call_llm(messages, temperature=0.1)
            analysis = json.loads(response)
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing query complexity: {e}")
            
            # Simple fallback analysis
            word_count = len(query.split())
            return {
                "complexity": "moderate" if word_count > 10 else "simple",
                "entity_count": 1,
                "relationship_count": 0,
                "requires_aggregation": False,
                "requires_multi_hop": False,
                "temporal_aspects": False,
                "ambiguity_level": "medium",
                "key_entities": [],
                "key_relationships": [],
                "reasoning": "Fallback analysis due to error"
            }
    
    async def _create_execution_plan(
        self,
        query: str,
        query_type: str,
        complexity_analysis: Dict[str, Any],
        resources: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create detailed execution plan"""
        
        try:
            planning_prompt = f"""
            Create a detailed execution plan for this query:
            
            Query: "{query}"
            Query Type: {query_type}
            Complexity Analysis: {json.dumps(complexity_analysis, indent=2)}
            Available Resources: {json.dumps(resources, indent=2)}
            
            Create an execution plan with these steps:
            1. Pre-processing (entity extraction, query expansion)
            2. Primary retrieval strategy
            3. Secondary retrieval (if needed)
            4. Result fusion and ranking
            5. Post-processing and filtering
            
            Return a JSON response with:
            {{
                "steps": [
                    {{
                        "step_number": 1,
                        "step_name": "string",
                        "action": "string",
                        "method": "vector_search|graph_traversal|entity_lookup|hybrid",
                        "parameters": {{}},
                        "expected_output": "string",
                        "confidence": float,
                        "fallback_action": "string"
                    }}
                ],
                "parallel_steps": ["step_numbers_that_can_run_in_parallel"],
                "total_estimated_time_ms": number,
                "confidence": float,
                "reasoning": "explanation of plan choices",
                "risk_factors": ["potential issues"],
                "success_criteria": ["how to measure success"]
            }}
            """
            
            messages = [
                {"role": "system", "content": "You are an expert query execution planner. Return only valid JSON."},
                {"role": "user", "content": planning_prompt}
            ]
            
            response = await self._call_llm(messages, temperature=0.2, max_tokens=2000)
            plan = json.loads(response)
            
            # Validate and enhance plan
            plan = self._validate_and_enhance_plan(plan, query_type, complexity_analysis)
            
            return plan
            
        except Exception as e:
            logger.error(f"Error creating execution plan: {e}")
            
            # Return structured fallback plan
            return self._structured_fallback_plan(query, query_type, complexity_analysis)
    
    def _validate_and_enhance_plan(
        self,
        plan: Dict[str, Any],
        query_type: str,
        complexity_analysis: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate and enhance the generated plan"""
        
        # Ensure required fields
        if "steps" not in plan:
            plan["steps"] = []
        if "confidence" not in plan:
            plan["confidence"] = 0.7
        if "reasoning" not in plan:
            plan["reasoning"] = "Generated plan"
        
        # Add default steps if none provided
        if not plan["steps"]:
            plan["steps"] = self._get_default_steps(query_type)
        
        # Enhance steps based on complexity
        if complexity_analysis.get("requires_multi_hop", False):
            plan = self._add_multi_hop_steps(plan)
        
        if complexity_analysis.get("requires_aggregation", False):
            plan = self._add_aggregation_steps(plan)
        
        # Set realistic time estimates
        total_time = sum(step.get("estimated_time_ms", 500) for step in plan["steps"])
        plan["total_estimated_time_ms"] = total_time
        
        return plan
    
    def _get_default_steps(self, query_type: str) -> List[Dict[str, Any]]:
        """Get default execution steps based on query type"""
        
        if query_type == "semantic":
            return [
                {
                    "step_number": 1,
                    "step_name": "Vector Search",
                    "action": "Perform semantic similarity search",
                    "method": "vector_search",
                    "parameters": {"top_k": 10, "threshold": 0.7},
                    "expected_output": "Ranked list of similar content",
                    "confidence": 0.8,
                    "estimated_time_ms": 300
                },
                {
                    "step_number": 2,
                    "step_name": "Result Ranking",
                    "action": "Rank and filter results",
                    "method": "ranking",
                    "parameters": {"rerank": True},
                    "expected_output": "Final ranked results",
                    "confidence": 0.9,
                    "estimated_time_ms": 100
                }
            ]
        
        elif query_type == "relational":
            return [
                {
                    "step_number": 1,
                    "step_name": "Entity Identification",
                    "action": "Identify entities in query",
                    "method": "entity_lookup",
                    "parameters": {"fuzzy_match": True},
                    "expected_output": "List of identified entities",
                    "confidence": 0.8,
                    "estimated_time_ms": 200
                },
                {
                    "step_number": 2,
                    "step_name": "Graph Traversal",
                    "action": "Traverse knowledge graph",
                    "method": "graph_traversal",
                    "parameters": {"max_depth": 3, "relationship_filter": []},
                    "expected_output": "Connected entities and relationships",
                    "confidence": 0.85,
                    "estimated_time_ms": 400
                }
            ]
        
        else:  # hybrid
            return [
                {
                    "step_number": 1,
                    "step_name": "Parallel Retrieval",
                    "action": "Run vector and graph search in parallel",
                    "method": "hybrid",
                    "parameters": {"vector_weight": 0.6, "graph_weight": 0.4},
                    "expected_output": "Combined search results",
                    "confidence": 0.7,
                    "estimated_time_ms": 500
                },
                {
                    "step_number": 2,
                    "step_name": "Result Fusion",
                    "action": "Merge and rank results from multiple sources",
                    "method": "fusion",
                    "parameters": {"fusion_method": "rrf"},
                    "expected_output": "Unified ranked results",
                    "confidence": 0.8,
                    "estimated_time_ms": 200
                }
            ]
    
    def _add_multi_hop_steps(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Add multi-hop reasoning steps to the plan"""
        
        multi_hop_step = {
            "step_number": len(plan["steps"]) + 1,
            "step_name": "Multi-hop Reasoning",
            "action": "Follow entity relationships for multi-hop reasoning",
            "method": "graph_traversal",
            "parameters": {"max_depth": 4, "breadth_first": True},
            "expected_output": "Multi-hop relationship paths",
            "confidence": 0.7,
            "estimated_time_ms": 600
        }
        
        plan["steps"].append(multi_hop_step)
        return plan
    
    def _add_aggregation_steps(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Add aggregation steps to the plan"""
        
        aggregation_step = {
            "step_number": len(plan["steps"]) + 1,
            "step_name": "Result Aggregation",
            "action": "Aggregate and summarize retrieved information",
            "method": "aggregation",
            "parameters": {"aggregation_type": "summary"},
            "expected_output": "Aggregated summary of results",
            "confidence": 0.8,
            "estimated_time_ms": 300
        }
        
        plan["steps"].append(aggregation_step)
        return plan
    
    async def _create_fallback_plan(
        self,
        query: str,
        query_type: str
    ) -> Dict[str, Any]:
        """Create a simple fallback plan"""
        
        return {
            "steps": [
                {
                    "step_number": 1,
                    "step_name": "Simple Search",
                    "action": "Perform basic keyword search",
                    "method": "vector_search",
                    "parameters": {"top_k": 5, "threshold": 0.5},
                    "expected_output": "Basic search results",
                    "confidence": 0.6,
                    "estimated_time_ms": 200
                }
            ],
            "total_estimated_time_ms": 200,
            "confidence": 0.6,
            "reasoning": "Fallback plan for error recovery"
        }
    
    def _structured_fallback_plan(
        self,
        query: str,
        query_type: str,
        complexity_analysis: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create a structured fallback plan based on available information"""
        
        steps = self._get_default_steps(query_type)
        
        return {
            "steps": steps,
            "parallel_steps": [],
            "total_estimated_time_ms": sum(s.get("estimated_time_ms", 300) for s in steps),
            "confidence": 0.6,
            "reasoning": "Structured fallback plan generated due to planning error",
            "risk_factors": ["Limited planning capability", "May not handle complexity optimally"],
            "success_criteria": ["Returns relevant results", "Completes within time limit"]
        }
    
    def _simple_fallback_plan(self, query: str) -> Dict[str, Any]:
        """Create the simplest possible fallback plan"""
        
        return {
            "steps": [
                {
                    "step_number": 1,
                    "step_name": "Basic Search",
                    "action": "Perform basic search",
                    "method": "vector_search",
                    "parameters": {"top_k": 5},
                    "expected_output": "Search results",
                    "confidence": 0.5,
                    "estimated_time_ms": 300
                }
            ],
            "total_estimated_time_ms": 300,
            "confidence": 0.5,
            "reasoning": "Simple fallback due to error"
        }
    
    def _build_planning_prompt(self) -> str:
        """Build the system prompt for the planning agent"""
        
        return """
        You are an expert query execution planner for a knowledge graph RAG system.
        
        Your role is to analyze queries and create optimal execution plans that:
        1. Break complex queries into manageable steps
        2. Choose appropriate retrieval methods (vector search, graph traversal, entity lookup)
        3. Plan parallel execution where possible
        4. Include fallback strategies for each step
        5. Estimate execution time and confidence levels
        
        Available retrieval methods:
        - vector_search: Semantic similarity using embeddings
        - graph_traversal: Following relationships in knowledge graph
        - entity_lookup: Direct entity search and matching
        - hybrid: Combination of multiple methods
        - aggregation: Summarizing and combining results
        - ranking: Scoring and ordering results
        
        Always return valid JSON responses with detailed step-by-step plans.
        Consider query complexity, available resources, and potential failure modes.
        """