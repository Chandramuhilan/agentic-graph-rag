from fastapi import APIRouter, File, UploadFile, HTTPException, BackgroundTasks, Depends
from fastapi.responses import JSONResponse
from typing import List, Optional
import uuid
import logging

from app.models.document import DocumentCreate, DocumentResponse, IngestionStatus
from app.services.document_processor import DocumentProcessor
from app.services.auth import get_current_user
from app.utils.background_tasks import process_document_task

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    ontology_id: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """
    Upload and process a document for knowledge graph extraction.
    
    Supports: PDF, DOCX, TXT, CSV, XLSX files
    """
    try:
        # Validate file type
        allowed_types = ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 
                        'text/plain', 'text/csv', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']
        
        if file.content_type not in allowed_types:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {file.content_type}")
        
        # Generate document ID
        document_id = str(uuid.uuid4())
        
        # Save file metadata
        doc_processor = DocumentProcessor()
        document_metadata = await doc_processor.save_document_metadata(
            document_id=document_id,
            filename=file.filename,
            content_type=file.content_type,
            size=file.size,
            user_id=current_user["id"],
            ontology_id=ontology_id
        )
        
        # Start background processing
        background_tasks.add_task(
            process_document_task,
            document_id=document_id,
            file_content=await file.read(),
            filename=file.filename,
            content_type=file.content_type,
            ontology_id=ontology_id,
            user_id=current_user["id"]
        )
        
        return DocumentResponse(
            id=document_id,
            filename=file.filename,
            status=IngestionStatus.PROCESSING,
            message="Document uploaded successfully. Processing started.",
            **document_metadata
        )
        
    except Exception as e:
        logger.error(f"Error uploading document: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error uploading document: {str(e)}")

@router.get("/status/{document_id}", response_model=DocumentResponse)
async def get_document_status(
    document_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get processing status of a document"""
    try:
        doc_processor = DocumentProcessor()
        document = await doc_processor.get_document_status(document_id)
        
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Check if user owns the document
        if document.user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        return document
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting document status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting document status: {str(e)}")

@router.get("/list", response_model=List[DocumentResponse])
async def list_documents(
    skip: int = 0,
    limit: int = 100,
    status: Optional[IngestionStatus] = None,
    current_user: dict = Depends(get_current_user)
):
    """List user's documents with optional filtering"""
    try:
        doc_processor = DocumentProcessor()
        documents = await doc_processor.list_user_documents(
            user_id=current_user["id"],
            skip=skip,
            limit=limit,
            status=status
        )
        
        return documents
        
    except Exception as e:
        logger.error(f"Error listing documents: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error listing documents: {str(e)}")

@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Delete a document and its associated knowledge graph data"""
    try:
        doc_processor = DocumentProcessor()
        
        # Check if document exists and user owns it
        document = await doc_processor.get_document_status(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        if document.user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Delete document and associated data
        await doc_processor.delete_document(document_id)
        
        return {"message": "Document deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting document: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error deleting document: {str(e)}")

@router.post("/{document_id}/reprocess")
async def reprocess_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    ontology_id: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """Reprocess a document with updated ontology or settings"""
    try:
        doc_processor = DocumentProcessor()
        
        # Check if document exists and user owns it
        document = await doc_processor.get_document_status(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        if document.user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Start reprocessing
        background_tasks.add_task(
            process_document_task,
            document_id=document_id,
            file_content=None,  # Will read from storage
            filename=document.filename,
            content_type=document.content_type,
            ontology_id=ontology_id or document.ontology_id,
            user_id=current_user["id"],
            reprocess=True
        )
        
        # Update status
        await doc_processor.update_document_status(document_id, IngestionStatus.PROCESSING)
        
        return {"message": "Document reprocessing started"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error reprocessing document: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error reprocessing document: {str(e)}")