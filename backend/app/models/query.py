from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional, Dict, Any, Union
from enum import Enum

class QueryType(str, Enum):
    SEMANTIC = "semantic"
    RELATIONAL = "relational" 
    HYBRID = "hybrid"
    AUTO = "auto"  # Let agents decide

class RetrievalStrategy(str, Enum):
    VECTOR_ONLY = "vector_only"
    GRAPH_ONLY = "graph_only"
    HYBRID = "hybrid"
    ADAPTIVE = "adaptive"

class QueryRequest(BaseModel):
    query: str = Field(..., description="Natural language query")
    ontology_id: Optional[str] = Field(None, description="Specific ontology to query against")
    document_ids: Optional[List[str]] = Field(None, description="Specific documents to search in")
    query_type: QueryType = Field(QueryType.AUTO, description="Type of query processing")
    max_results: int = Field(10, ge=1, le=100, description="Maximum number of results")
    include_provenance: bool = Field(True, description="Include provenance information")
    retrieval_strategy: RetrievalStrategy = Field(RetrievalStrategy.ADAPTIVE, description="Retrieval strategy")
    
class ProvenanceInfo(BaseModel):
    source_document_id: str
    source_document_name: str
    chunk_id: Optional[str] = None
    chunk_index: Optional[int] = None
    character_range: Optional[Dict[str, int]] = None  # {"start": 0, "end": 100}
    confidence_score: float = Field(ge=0.0, le=1.0)
    extraction_method: str  # "vector_search", "graph_traversal", "hybrid"
    
class EntityReference(BaseModel):
    entity_id: str
    entity_name: str
    entity_type: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    
class RelationReference(BaseModel):
    relation_id: str
    relation_type: str
    source_entity: EntityReference
    target_entity: EntityReference
    confidence_score: float = Field(ge=0.0, le=1.0)

class RetrievalResult(BaseModel):
    result_id: str
    content: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    result_type: str  # "chunk", "entity", "relation", "summary"
    provenance: List[ProvenanceInfo]
    entities: List[EntityReference] = []
    relations: List[RelationReference] = []
    metadata: Optional[Dict[str, Any]] = None

class AgentDecision(BaseModel):
    agent_name: str
    decision: str
    reasoning: str
    confidence: float = Field(ge=0.0, le=1.0)
    execution_time_ms: int

class QueryResponse(BaseModel):
    query_id: str
    query: str
    answer: str
    results: List[RetrievalResult]
    agent_decisions: List[AgentDecision]
    total_results: int
    processing_time_ms: int
    query_classification: QueryType
    retrieval_strategy_used: RetrievalStrategy
    
    # Metrics
    vector_search_time_ms: Optional[int] = None
    graph_search_time_ms: Optional[int] = None
    llm_generation_time_ms: Optional[int] = None
    
    created_at: datetime = Field(default_factory=datetime.utcnow)

class QueryHistoryItem(BaseModel):
    query_id: str
    query: str
    answer_preview: str  # Truncated answer
    query_type: QueryType
    total_results: int
    processing_time_ms: int
    created_at: datetime
    rating: Optional[int] = None  # User feedback rating 1-5

class QuerySuggestion(BaseModel):
    suggestion: str
    category: str  # "entity", "relation", "topic", "document"
    confidence: float = Field(ge=0.0, le=1.0)
    preview: Optional[str] = None  # Preview of what this query might return

class StreamingChunk(BaseModel):
    type: str  # "classification", "planning", "retrieval", "generation", "provenance", "complete", "error"
    data: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# Specific streaming chunk types
class ClassificationChunk(StreamingChunk):
    type: str = "classification"
    data: Dict[str, Any]  # Contains query_type, confidence, reasoning

class PlanningChunk(StreamingChunk):
    type: str = "planning"
    data: Dict[str, Any]  # Contains retrieval_plan, estimated_time

class RetrievalChunk(StreamingChunk):
    type: str = "retrieval"
    data: Dict[str, Any]  # Contains progress, current_step, partial_results

class GenerationChunk(StreamingChunk):
    type: str = "generation"
    data: Dict[str, Any]  # Contains partial_text, is_complete

class ProvenanceChunk(StreamingChunk):
    type: str = "provenance"
    data: Dict[str, Any]  # Contains provenance_info, source_mapping

class CompleteChunk(StreamingChunk):
    type: str = "complete"
    data: Dict[str, Any]  # Contains final_response, summary_stats

class ErrorChunk(StreamingChunk):
    type: str = "error"
    data: Dict[str, Any]  # Contains error_message, error_type, recovery_suggestions