"""
LLM-Powered Query Generation Service
Converts natural language to Cypher/Gremlin queries dynamically
"""
import logging
from typing import Dict, Any, Optional, List
from enum import Enum
import json
from openai import AsyncOpenAI
from app.services.graph_db_interface import QueryLanguage, GraphDatabaseInterface
from app.services.graph_db_factory import get_graph_db
from app.utils.config import settings

logger = logging.getLogger(__name__)


class QueryType(str, Enum):
    """Types of graph queries"""
    FIND_ENTITIES = "find_entities"
    FIND_RELATIONSHIPS = "find_relationships"
    PATH_FINDING = "path_finding"
    SUBGRAPH_EXTRACTION = "subgraph_extraction"
    AGGREGATION = "aggregation"
    PATTERN_MATCHING = "pattern_matching"


class QueryGenerator:
    """Generate graph database queries from natural language"""
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL
    
    async def generate_query(
        self,
        natural_language: str,
        query_language: QueryLanguage,
        schema: Optional[Dict[str, Any]] = None,
        examples: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        Generate graph query from natural language
        
        Args:
            natural_language: User's natural language query
            query_language: Target query language (Cypher or Gremlin)
            schema: Graph schema for context
            examples: Few-shot examples
            
        Returns:
            Dict with query, parameters, and reasoning
        """
        # Build prompt with context
        prompt = self._build_prompt(
            natural_language,
            query_language,
            schema,
            examples
        )
        
        # Generate query using LLM
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": self._get_system_prompt(query_language)
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.1,  # Low temperature for consistency
            response_format={"type": "json_object"}
        )
        
        # Parse response
        result = json.loads(response.choices[0].message.content)
        
        # Validate query
        is_valid, validation_message = await self._validate_query(
            result.get("query", ""),
            query_language
        )
        
        result["is_valid"] = is_valid
        result["validation_message"] = validation_message
        
        return result
    
    def _get_system_prompt(self, query_language: QueryLanguage) -> str:
        """Get system prompt for query generation"""
        if query_language == QueryLanguage.CYPHER:
            return """You are an expert Neo4j Cypher query generator.
Your task is to convert natural language questions into valid Cypher queries.

Guidelines:
- Use MATCH for pattern matching
- Use WHERE for filtering
- Use RETURN to specify output
- Use relationships like -[:RELATION_TYPE]->
- Use parameterized queries with $param syntax
- Keep queries efficient with LIMIT when appropriate
- Use OPTIONAL MATCH for optional patterns
- Include reasoning about your query strategy

Return JSON with:
{
    "query": "MATCH (n:Label) RETURN n",
    "parameters": {"key": "value"},
    "reasoning": "Explanation of query strategy",
    "query_type": "find_entities|find_relationships|path_finding|etc"
}"""
        else:  # Gremlin
            return """You are an expert Gremlin query generator for graph databases.
Your task is to convert natural language questions into valid Gremlin queries.

Guidelines:
- Start with g.V() for vertices or g.E() for edges
- Use hasLabel() for filtering by type
- Use has() for property filtering
- Use out(), in(), both() for traversal
- Use path() for path queries
- Use valueMap() to get properties
- Keep queries efficient with limit()
- Include reasoning about your query strategy

Return JSON with:
{
    "query": "g.V().hasLabel('Label').valueMap()",
    "parameters": {},
    "reasoning": "Explanation of query strategy",
    "query_type": "find_entities|find_relationships|path_finding|etc"
}"""
    
    def _build_prompt(
        self,
        natural_language: str,
        query_language: QueryLanguage,
        schema: Optional[Dict[str, Any]],
        examples: Optional[List[Dict[str, str]]]
    ) -> str:
        """Build prompt with context"""
        prompt_parts = [
            f"Convert this natural language query to {query_language.value}:",
            f"\nQuery: {natural_language}\n"
        ]
        
        # Add schema context
        if schema:
            prompt_parts.append("\nGraph Schema:")
            prompt_parts.append(f"Node Types: {', '.join([n['label'] for n in schema.get('nodes', [])])}")
            prompt_parts.append(f"Relationship Types: {', '.join([r['type'] for r in schema.get('relationships', [])])}")
        
        # Add few-shot examples
        if examples:
            prompt_parts.append("\nExamples:")
            for ex in examples[:3]:  # Limit to 3 examples
                prompt_parts.append(f"\nNL: {ex.get('natural_language', '')}")
                prompt_parts.append(f"Query: {ex.get('query', '')}")
        
        return "\n".join(prompt_parts)
    
    async def _validate_query(
        self,
        query: str,
        query_language: QueryLanguage
    ) -> tuple[bool, str]:
        """
        Validate generated query syntax
        
        Returns:
            (is_valid, message)
        """
        if not query:
            return False, "Empty query"
        
        # Basic syntax checks
        if query_language == QueryLanguage.CYPHER:
            # Check for basic Cypher keywords
            required_keywords = ["MATCH", "RETURN", "CREATE", "MERGE", "DELETE"]
            has_keyword = any(kw in query.upper() for kw in required_keywords)
            if not has_keyword:
                return False, "Query missing required Cypher keyword"
            
            # Check for balanced parentheses
            if query.count("(") != query.count(")"):
                return False, "Unbalanced parentheses"
        
        else:  # Gremlin
            # Check for Gremlin traversal start
            if not (query.strip().startswith("g.V(") or query.strip().startswith("g.E(")):
                return False, "Gremlin query must start with g.V() or g.E()"
            
            # Check for balanced parentheses
            if query.count("(") != query.count(")"):
                return False, "Unbalanced parentheses"
        
        return True, "Query syntax valid"
    
    async def classify_query_intent(
        self,
        natural_language: str
    ) -> QueryType:
        """
        Classify the intent of a natural language query
        
        Returns:
            QueryType enum
        """
        prompt = f"""Classify this graph query intent:

Query: {natural_language}

Choose one:
- find_entities: Looking for specific nodes/entities
- find_relationships: Looking for connections between entities
- path_finding: Finding paths between entities
- subgraph_extraction: Extracting a subgraph
- aggregation: Counting, summing, or aggregating data
- pattern_matching: Complex pattern matching

Return JSON: {{"query_type": "..."}}"""
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a query intent classifier."},
                {"role": "user", "content": prompt}
            ],
            temperature=0,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        query_type_str = result.get("query_type", "find_entities")
        
        try:
            return QueryType(query_type_str)
        except ValueError:
            return QueryType.FIND_ENTITIES
    
    async def optimize_query(
        self,
        query: str,
        query_language: QueryLanguage,
        schema: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Optimize a graph query for performance
        
        Returns:
            Dict with optimized query and explanation
        """
        prompt = f"""Optimize this {query_language.value} query for performance:

Query:
{query}

{"Schema: " + str(schema) if schema else ""}

Provide:
1. Optimized query
2. Explanation of optimizations
3. Estimated performance improvement

Return JSON with 'optimized_query', 'optimizations', 'performance_notes'"""
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": f"You are a {query_language.value} query optimization expert."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            response_format={"type": "json_object"}
        )
        
        return json.loads(response.choices[0].message.content)


class AdaptiveQueryService:
    """
    Adaptive query service that intelligently routes queries
    and generates optimal execution strategies
    """
    
    def __init__(self):
        self.generator = QueryGenerator()
    
    async def execute_natural_language_query(
        self,
        natural_language: str,
        graph_db: Optional[GraphDatabaseInterface] = None
    ) -> Dict[str, Any]:
        """
        Execute natural language query with full pipeline:
        1. Classify intent
        2. Get schema
        3. Generate query
        4. Optimize query
        5. Execute query
        6. Return results with provenance
        """
        if graph_db is None:
            graph_db = await get_graph_db()
        
        # Step 1: Classify intent
        query_intent = await self.generator.classify_query_intent(natural_language)
        logger.info(f"Query intent: {query_intent.value}")
        
        # Step 2: Get schema
        schema = await graph_db.get_schema()
        
        # Step 3: Generate query
        query_language = graph_db.get_query_language()
        generated = await self.generator.generate_query(
            natural_language,
            query_language,
            schema=schema
        )
        
        if not generated.get("is_valid"):
            return {
                "success": False,
                "error": f"Invalid query: {generated.get('validation_message')}",
                "generated_query": generated.get("query", ""),
                "reasoning": generated.get("reasoning", "")
            }
        
        # Step 4: Optimize query (optional)
        optimized = await self.generator.optimize_query(
            generated["query"],
            query_language,
            schema
        )
        
        final_query = optimized.get("optimized_query", generated["query"])
        
        # Step 5: Execute query
        try:
            results = await graph_db.execute_query(
                final_query,
                generated.get("parameters", {})
            )
            
            return {
                "success": True,
                "results": results,
                "query_metadata": {
                    "natural_language": natural_language,
                    "query_intent": query_intent.value,
                    "query_language": query_language.value,
                    "generated_query": generated["query"],
                    "optimized_query": final_query,
                    "reasoning": generated.get("reasoning", ""),
                    "optimizations": optimized.get("optimizations", ""),
                    "parameters": generated.get("parameters", {})
                }
            }
        
        except Exception as e:
            logger.error(f"Query execution error: {e}")
            return {
                "success": False,
                "error": str(e),
                "generated_query": final_query,
                "reasoning": generated.get("reasoning", "")
            }
    
    async def explain_query(
        self,
        query: str,
        query_language: QueryLanguage
    ) -> Dict[str, Any]:
        """
        Explain what a graph query does in natural language
        """
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        
        prompt = f"""Explain this {query_language.value} query in simple terms:

Query:
{query}

Provide:
1. What the query does
2. What data it returns
3. How it traverses the graph
4. Any performance considerations

Return JSON with 'explanation', 'returns', 'traversal', 'performance'"""
        
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "You are a graph query explainer."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        return json.loads(response.choices[0].message.content)
