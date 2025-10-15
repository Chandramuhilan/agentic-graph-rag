from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum

class AttributeType(str, Enum):
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    JSON = "json"

class EntityType(BaseModel):
    name: str = Field(..., description="Entity type name (e.g., 'Person', 'Organization')")
    description: Optional[str] = Field(None, description="Description of the entity type")
    color: Optional[str] = Field("#3498db", description="Display color for visualization")
    icon: Optional[str] = Field(None, description="Icon identifier for UI")
    attributes: List[str] = Field(default_factory=list, description="List of attribute names")
    
class RelationType(BaseModel):
    name: str = Field(..., description="Relation type name (e.g., 'works_for', 'located_in')")
    description: Optional[str] = Field(None, description="Description of the relation")
    source_entity_types: List[str] = Field(..., description="Valid source entity types")
    target_entity_types: List[str] = Field(..., description="Valid target entity types")
    is_directed: bool = Field(True, description="Whether the relation is directional")
    color: Optional[str] = Field("#2ecc71", description="Display color for visualization")
    attributes: List[str] = Field(default_factory=list, description="List of attribute names")

class AttributeDefinition(BaseModel):
    name: str = Field(..., description="Attribute name")
    type: AttributeType = Field(..., description="Data type of the attribute")
    description: Optional[str] = Field(None, description="Description of the attribute")
    required: bool = Field(False, description="Whether the attribute is required")
    default_value: Optional[Any] = Field(None, description="Default value")
    constraints: Optional[Dict[str, Any]] = Field(None, description="Additional constraints")

class OntologyCreate(BaseModel):
    name: str = Field(..., description="Ontology name")
    description: Optional[str] = Field(None, description="Description of the ontology")
    entity_types: List[EntityType] = Field(default_factory=list, description="Entity type definitions")
    relation_types: List[RelationType] = Field(default_factory=list, description="Relation type definitions")
    attributes: List[AttributeDefinition] = Field(default_factory=list, description="Attribute definitions")

class OntologyUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Updated ontology name")
    description: Optional[str] = Field(None, description="Updated description")
    entity_types: Optional[List[EntityType]] = Field(None, description="Updated entity types")
    relation_types: Optional[List[RelationType]] = Field(None, description="Updated relation types")
    attributes: Optional[List[AttributeDefinition]] = Field(None, description="Updated attributes")
    reprocess_documents: bool = Field(False, description="Whether to reprocess associated documents")

class OntologyResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    user_id: str
    entity_types: List[EntityType]
    relation_types: List[RelationType] 
    attributes: List[AttributeDefinition]
    version: int = Field(default=1, description="Ontology version number")
    created_at: datetime
    updated_at: datetime
    
    # Statistics
    total_entities: Optional[int] = None
    total_relations: Optional[int] = None
    document_count: Optional[int] = None
    
    class Config:
        from_attributes = True

class OntologyValidationResult(BaseModel):
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)

class OntologySuggestion(BaseModel):
    suggestion_type: str  # "add_entity_type", "add_relation_type", "modify_attribute", etc.
    title: str
    description: str
    confidence: float = Field(ge=0.0, le=1.0)
    auto_applicable: bool = Field(False, description="Whether this can be auto-applied")
    data: Dict[str, Any] = Field(default_factory=dict, description="Suggestion-specific data")

class EntityTypeUsage(BaseModel):
    entity_type: str
    count: int
    documents: List[str]
    sample_entities: List[str]

class RelationTypeUsage(BaseModel):
    relation_type: str
    count: int
    source_types: List[str]
    target_types: List[str]
    sample_relations: List[Dict[str, str]]

class OntologyAnalytics(BaseModel):
    ontology_id: str
    entity_type_usage: List[EntityTypeUsage]
    relation_type_usage: List[RelationTypeUsage]
    coverage_metrics: Dict[str, float]  # Percentage of entities/relations that match ontology
    quality_metrics: Dict[str, float]   # Consistency, completeness scores
    generated_at: datetime = Field(default_factory=datetime.utcnow)