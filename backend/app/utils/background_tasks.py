import asyncio
import logging
from typing import Optional

from app.services.document_processor import DocumentProcessor
from app.services.knowledge_graph import KnowledgeGraphService
from app.services.embeddings import EmbeddingService
from app.models.document import IngestionStatus

logger = logging.getLogger(__name__)

async def process_document_task(
    document_id: str,
    file_content: Optional[bytes],
    filename: str,
    content_type: str,
    ontology_id: Optional[str],
    user_id: str,
    reprocess: bool = False
):
    """
    Background task to process uploaded documents.
    
    This task handles the complete document-to-graph pipeline:
    1. Extract text from document
    2. Chunk text for processing
    3. Extract entities and relations using LLM
    4. Generate embeddings
    5. Build knowledge graph
    6. Store in vector database
    """
    
    doc_processor = DocumentProcessor()
    kg_service = KnowledgeGraphService()
    embedding_service = EmbeddingService()
    
    try:
        logger.info(f"Starting document processing for {document_id}")
        
        # Update status to processing
        await doc_processor.update_document_status(document_id, IngestionStatus.PROCESSING)
        
        # Step 1: Get or extract document content
        if reprocess or file_content is None:
            # Load existing file for reprocessing
            file_content = await doc_processor.get_file_content(document_id, filename)
        else:
            # Save new upload
            await doc_processor.save_file(document_id, file_content, filename)
        
        # Step 2: Extract text content
        logger.info(f"Extracting text from {filename}")
        text_content = await doc_processor.extract_text(file_content, content_type)
        
        if not text_content.strip():
            raise ValueError("No text content extracted from document")
        
        # Step 3: Chunk the text
        logger.info(f"Chunking text for document {document_id}")
        chunks = doc_processor.chunk_text(text_content)
        
        if not chunks:
            raise ValueError("No chunks created from document")
        
        # Step 4: Generate embeddings for chunks
        logger.info(f"Generating embeddings for {len(chunks)} chunks")
        chunk_embeddings = []
        
        for i, chunk in enumerate(chunks):
            try:
                embedding = await embedding_service.generate_embedding(chunk["content"])
                chunk_embeddings.append({
                    **chunk,
                    "embedding": embedding,
                    "document_id": document_id
                })
                logger.debug(f"Generated embedding for chunk {i+1}/{len(chunks)}")
            except Exception as e:
                logger.warning(f"Failed to generate embedding for chunk {i}: {str(e)}")
                continue
        
        # Step 5: Extract entities and relations using LLM
        logger.info(f"Extracting entities and relations from chunks")
        
        all_entities = []
        all_relations = []
        
        for i, chunk_data in enumerate(chunk_embeddings):
            try:
                # Extract entities and relations from chunk
                entities, relations = await kg_service.extract_entities_and_relations(
                    chunk_data["content"],
                    ontology_id=ontology_id,
                    chunk_metadata={
                        "document_id": document_id,
                        "chunk_index": i,
                        "char_start": chunk_data["start_char"],
                        "char_end": chunk_data["end_char"]
                    }
                )
                
                all_entities.extend(entities)
                all_relations.extend(relations)
                
                logger.debug(f"Extracted {len(entities)} entities and {len(relations)} relations from chunk {i+1}")
                
            except Exception as e:
                logger.warning(f"Failed to extract entities/relations from chunk {i}: {str(e)}")
                continue
        
        # Step 6: Deduplicate and resolve entities
        logger.info("Deduplicating and resolving entities")
        resolved_entities = await kg_service.deduplicate_entities(all_entities)
        resolved_relations = await kg_service.resolve_relations(all_relations, resolved_entities)
        
        # Step 7: Build knowledge graph
        logger.info(f"Building knowledge graph with {len(resolved_entities)} entities and {len(resolved_relations)} relations")
        graph_stats = await kg_service.build_knowledge_graph(
            document_id=document_id,
            entities=resolved_entities,
            relations=resolved_relations,
            user_id=user_id
        )
        
        # Step 8: Store chunk embeddings in vector database
        logger.info("Storing embeddings in vector database")
        await embedding_service.store_chunk_embeddings(
            document_id=document_id,
            chunk_embeddings=chunk_embeddings
        )
        
        # Step 9: Generate entity embeddings and store
        logger.info("Generating and storing entity embeddings")
        entity_embeddings = []
        for entity in resolved_entities:
            try:
                embedding = await embedding_service.generate_embedding(
                    f"{entity['name']}: {entity.get('description', '')}"
                )
                entity_embeddings.append({
                    "entity_id": entity["id"],
                    "name": entity["name"],
                    "type": entity["type"],
                    "embedding": embedding,
                    "document_id": document_id
                })
            except Exception as e:
                logger.warning(f"Failed to generate embedding for entity {entity['name']}: {str(e)}")
                continue
        
        await embedding_service.store_entity_embeddings(
            document_id=document_id,
            entity_embeddings=entity_embeddings
        )
        
        # Step 10: Update document status to completed
        await doc_processor.update_document_status(document_id, IngestionStatus.COMPLETED)
        
        logger.info(f"Successfully processed document {document_id}")
        logger.info(f"Processing stats: {len(chunks)} chunks, {len(resolved_entities)} entities, {len(resolved_relations)} relations")
        
    except Exception as e:
        logger.error(f"Error processing document {document_id}: {str(e)}")
        await doc_processor.update_document_status(document_id, IngestionStatus.FAILED)
        raise

async def update_ontology_task(ontology_id: str, changes: dict):
    """Background task to update ontology and reprocess affected documents"""
    
    try:
        logger.info(f"Starting ontology update for {ontology_id}")
        
        # Update ontology
        kg_service = KnowledgeGraphService()
        await kg_service.update_ontology(ontology_id, changes)
        
        # Get all documents using this ontology
        doc_processor = DocumentProcessor()
        # In real implementation, query documents by ontology_id
        affected_documents = []  # Mock empty list
        
        # Reprocess affected documents
        for doc_id in affected_documents:
            await process_document_task(
                document_id=doc_id,
                file_content=None,
                filename="",  # Will be retrieved
                content_type="",  # Will be retrieved
                ontology_id=ontology_id,
                user_id="",  # Will be retrieved
                reprocess=True
            )
        
        logger.info(f"Completed ontology update for {ontology_id}")
        
    except Exception as e:
        logger.error(f"Error updating ontology {ontology_id}: {str(e)}")
        raise

async def cleanup_old_data_task():
    """Background task to clean up old processed data"""
    
    try:
        logger.info("Starting cleanup of old data")
        
        # Clean up old embeddings, graph data, files, etc.
        # Implementation depends on retention policies
        
        logger.info("Completed cleanup of old data")
        
    except Exception as e:
        logger.error(f"Error during cleanup: {str(e)}")
        raise