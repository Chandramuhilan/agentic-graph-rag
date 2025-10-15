import io
import os
import uuid
import asyncio
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any, BinaryIO
from pathlib import Path

import pypdf
import pandas as pd
from docx import Document as DocxDocument
import aiofiles

from app.models.document import DocumentResponse, IngestionStatus, DocumentMetadata, ChunkCreate
from app.utils.config import settings

logger = logging.getLogger(__name__)

class DocumentProcessor:
    """Service for processing and managing documents"""
    
    def __init__(self):
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.upload_dir.mkdir(exist_ok=True)
    
    async def save_document_metadata(
        self, 
        document_id: str, 
        filename: str, 
        content_type: str, 
        size: int,
        user_id: str,
        ontology_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Save document metadata to database"""
        
        # In a real implementation, this would save to PostgreSQL
        # For now, return mock metadata
        metadata = {
            "user_id": user_id,
            "ontology_id": ontology_id,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "content_type": content_type,
            "size": size
        }
        
        logger.info(f"Saved metadata for document {document_id}")
        return metadata
    
    async def get_document_status(self, document_id: str) -> Optional[DocumentResponse]:
        """Get document processing status"""
        
        # Mock implementation - in real app, query from database
        mock_document = DocumentResponse(
            id=document_id,
            filename="sample.pdf",
            content_type="application/pdf",
            size=1024000,
            status=IngestionStatus.COMPLETED,
            user_id="user_001",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            total_chunks=10,
            processed_chunks=10,
            entities_extracted=45,
            relations_extracted=78
        )
        
        return mock_document
    
    async def list_user_documents(
        self, 
        user_id: str, 
        skip: int = 0, 
        limit: int = 100,
        status: Optional[IngestionStatus] = None
    ) -> List[DocumentResponse]:
        """List documents for a user"""
        
        # Mock implementation
        mock_docs = [
            DocumentResponse(
                id=f"doc_{i}",
                filename=f"document_{i}.pdf",
                content_type="application/pdf",
                size=1024000 + i * 1000,
                status=IngestionStatus.COMPLETED if i % 2 == 0 else IngestionStatus.PROCESSING,
                user_id=user_id,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                total_chunks=10 + i,
                processed_chunks=10 + i if i % 2 == 0 else 5,
                entities_extracted=40 + i * 5,
                relations_extracted=70 + i * 8
            )
            for i in range(skip, min(skip + limit, 5))
        ]
        
        if status:
            mock_docs = [doc for doc in mock_docs if doc.status == status]
        
        return mock_docs
    
    async def delete_document(self, document_id: str):
        """Delete document and associated data"""
        
        # In real implementation:
        # 1. Delete from vector database
        # 2. Delete from graph database  
        # 3. Delete file from storage
        # 4. Delete from PostgreSQL
        
        logger.info(f"Deleted document {document_id}")
    
    async def update_document_status(self, document_id: str, status: IngestionStatus):
        """Update document processing status"""
        
        # In real implementation, update database
        logger.info(f"Updated document {document_id} status to {status}")
    
    async def extract_text_from_pdf(self, file_content: bytes) -> str:
        """Extract text from PDF file"""
        try:
            pdf_file = io.BytesIO(file_content)
            pdf_reader = pypdf.PdfReader(pdf_file)
            
            text = ""
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
            
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {str(e)}")
            raise
    
    async def extract_text_from_docx(self, file_content: bytes) -> str:
        """Extract text from DOCX file"""
        try:
            docx_file = io.BytesIO(file_content)
            doc = DocxDocument(docx_file)
            
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from DOCX: {str(e)}")
            raise
    
    async def extract_text_from_csv(self, file_content: bytes) -> str:
        """Extract text from CSV file"""
        try:
            csv_file = io.StringIO(file_content.decode('utf-8'))
            df = pd.read_csv(csv_file)
            
            # Convert dataframe to text representation
            text = df.to_string(index=False)
            return text
        except Exception as e:
            logger.error(f"Error extracting text from CSV: {str(e)}")
            raise
    
    async def extract_text_from_xlsx(self, file_content: bytes) -> str:
        """Extract text from Excel file"""
        try:
            xlsx_file = io.BytesIO(file_content)
            df = pd.read_excel(xlsx_file)
            
            # Convert dataframe to text representation
            text = df.to_string(index=False)
            return text
        except Exception as e:
            logger.error(f"Error extracting text from Excel: {str(e)}")
            raise
    
    async def extract_text(self, file_content: bytes, content_type: str) -> str:
        """Extract text from file based on content type"""
        
        if content_type == "application/pdf":
            return await self.extract_text_from_pdf(file_content)
        elif content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            return await self.extract_text_from_docx(file_content)
        elif content_type == "text/plain":
            return file_content.decode('utf-8')
        elif content_type == "text/csv":
            return await self.extract_text_from_csv(file_content)
        elif content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
            return await self.extract_text_from_xlsx(file_content)
        else:
            raise ValueError(f"Unsupported content type: {content_type}")
    
    def chunk_text(self, text: str, chunk_size: int = None, overlap: int = None) -> List[Dict[str, Any]]:
        """Split text into chunks for processing"""
        
        chunk_size = chunk_size or settings.CHUNK_SIZE
        overlap = overlap or settings.CHUNK_OVERLAP
        
        chunks = []
        start = 0
        chunk_index = 0
        
        while start < len(text):
            end = start + chunk_size
            chunk_text = text[start:end]
            
            # Try to break at sentence boundaries
            if end < len(text):
                last_period = chunk_text.rfind('.')
                last_newline = chunk_text.rfind('\n')
                break_point = max(last_period, last_newline)
                
                if break_point > chunk_size * 0.7:  # Only break if we're not losing too much
                    end = start + break_point + 1
                    chunk_text = text[start:end]
            
            chunks.append({
                "index": chunk_index,
                "content": chunk_text.strip(),
                "start_char": start,
                "end_char": end,
                "metadata": {
                    "chunk_size": len(chunk_text),
                    "char_start": start,
                    "char_end": end
                }
            })
            
            chunk_index += 1
            start = end - overlap
            
            if start >= len(text):
                break
        
        return chunks
    
    async def save_file(self, document_id: str, file_content: bytes, filename: str) -> str:
        """Save uploaded file to storage"""
        
        file_path = self.upload_dir / f"{document_id}_{filename}"
        
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(file_content)
        
        logger.info(f"Saved file to {file_path}")
        return str(file_path)
    
    async def get_file_content(self, document_id: str, filename: str) -> bytes:
        """Retrieve file content from storage"""
        
        file_path = self.upload_dir / f"{document_id}_{filename}"
        
        async with aiofiles.open(file_path, 'rb') as f:
            content = await f.read()
        
        return content