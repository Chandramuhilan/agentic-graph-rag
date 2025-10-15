from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum

class IngestionStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing" 
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"

class DocumentCreate(BaseModel):
    filename: str
    content_type: str
    size: int
    ontology_id: Optional[str] = None

class DocumentResponse(BaseModel):
    id: str
    filename: str
    content_type: str
    size: int
    status: IngestionStatus
    user_id: str
    ontology_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    message: Optional[str] = None
    error_details: Optional[str] = None
    
    # Processing statistics
    total_chunks: Optional[int] = None
    processed_chunks: Optional[int] = None
    entities_extracted: Optional[int] = None
    relations_extracted: Optional[int] = None
    
    class Config:
        from_attributes = True

class DocumentMetadata(BaseModel):
    document_id: str
    title: Optional[str] = None
    author: Optional[str] = None
    creation_date: Optional[datetime] = None
    language: Optional[str] = None
    page_count: Optional[int] = None
    word_count: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None

class ChunkCreate(BaseModel):
    document_id: str
    chunk_index: int
    content: str
    metadata: Optional[Dict[str, Any]] = None
    embedding_vector: Optional[List[float]] = None

class ChunkResponse(BaseModel):
    id: str
    document_id: str
    chunk_index: int
    content: str
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

class ProcessingJob(BaseModel):
    job_id: str
    document_id: str
    job_type: str
    status: IngestionStatus
    progress: float = 0.0
    started_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None