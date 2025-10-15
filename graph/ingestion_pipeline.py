import asyncio
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

from neo4j import AsyncGraphDatabase
import openai
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document

from app.utils.config import settings

logger = logging.getLogger(__name__)

class KnowledgeGraphIngestionPipeline:
    """
    Complete pipeline for converting documents into knowledge graphs.
    
    This pipeline handles:
    1. Document preprocessing and chunking
    2. Entity and relation extraction using LLMs
    3. Entity resolution and deduplication
    4. Knowledge graph construction in Neo4j
    5. Metadata and provenance tracking
    """
    
    def __init__(self):
        self.neo4j_driver = AsyncGraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
        )
        self.openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ".", "!", "?", ",", " ", ""]
        )
    
    async def close(self):
        """Close database connections"""
        await self.neo4j_driver.close()
    
    async def process_document(
        self,
        document_id: str,
        content: str,
        filename: str,
        user_id: str,
        ontology_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process a complete document through the knowledge graph pipeline.
        
        Returns processing statistics and metadata.
        """
        
        try:
            logger.info(f"Starting knowledge graph processing for document {document_id}")
            
            # Step 1: Create document node
            await self._create_document_node(document_id, filename, user_id, ontology_id)
            
            # Step 2: Chunk the document
            chunks = self._chunk_document(content)
            logger.info(f"Created {len(chunks)} chunks for document {document_id}")
            
            # Step 3: Create chunk nodes
            chunk_ids = await self._create_chunk_nodes(document_id, chunks)
            
            # Step 4: Extract entities and relations
            all_entities = []
            all_relations = []
            
            for i, (chunk_id, chunk_content) in enumerate(zip(chunk_ids, chunks)):
                try:
                    entities, relations = await self._extract_entities_and_relations(
                        chunk_content, ontology_id, chunk_id, i
                    )
                    all_entities.extend(entities)
                    all_relations.extend(relations)
                    
                    logger.debug(f"Chunk {i}: extracted {len(entities)} entities, {len(relations)} relations")
                    
                except Exception as e:
                    logger.warning(f"Failed to process chunk {i}: {str(e)}")
                    continue
            
            # Step 5: Deduplicate and resolve entities
            resolved_entities = await self._deduplicate_entities(all_entities, user_id)
            logger.info(f"Resolved {len(all_entities)} entities to {len(resolved_entities)} unique entities")
            
            # Step 6: Create entity nodes
            entity_mapping = await self._create_entity_nodes(resolved_entities, user_id, ontology_id)
            
            # Step 7: Create relation edges
            relations_created = await self._create_relations(all_relations, entity_mapping)
            
            # Step 8: Create extraction relationships (entity -> chunk)
            await self._create_extraction_relationships(resolved_entities, entity_mapping)
            
            # Step 9: Calculate and store statistics
            stats = {
                "document_id": document_id,
                "chunks_created": len(chunks),
                "entities_extracted": len(all_entities),
                "entities_resolved": len(resolved_entities),
                "relations_created": relations_created,
                "processing_completed": datetime.utcnow().isoformat()
            }
            
            logger.info(f"Completed knowledge graph processing for document {document_id}")
            logger.info(f"Stats: {stats}")
            
            return stats
            
        except Exception as e:
            logger.error(f"Error in knowledge graph processing: {str(e)}")
            raise
    
    def _chunk_document(self, content: str) -> List[str]:
        """Split document content into chunks"""
        docs = [Document(page_content=content)]
        chunks = self.text_splitter.split_documents(docs)
        return [chunk.page_content for chunk in chunks]
    
    async def _create_document_node(
        self, 
        document_id: str, 
        filename: str, 
        user_id: str, 
        ontology_id: Optional[str]
    ):
        """Create document node in Neo4j"""
        
        query = """
        CREATE (d:Document {
            id: $document_id,
            filename: $filename,
            user_id: $user_id,
            ontology_id: $ontology_id,
            created_at: datetime()
        })
        """
        
        async with self.neo4j_driver.session() as session:
            await session.run(query, {
                "document_id": document_id,
                "filename": filename,
                "user_id": user_id,
                "ontology_id": ontology_id
            })
    
    async def _create_chunk_nodes(self, document_id: str, chunks: List[str]) -> List[str]:
        """Create chunk nodes and link to document"""
        
        chunk_ids = []
        
        for i, chunk_content in enumerate(chunks):
            chunk_id = f"{document_id}_chunk_{i}"
            chunk_ids.append(chunk_id)
            
            query = """
            MATCH (d:Document {id: $document_id})
            CREATE (c:Chunk {
                id: $chunk_id,
                document_id: $document_id,
                chunk_index: $chunk_index,
                content: $content,
                created_at: datetime()
            })
            CREATE (d)-[:CONTAINS {order: $chunk_index}]->(c)
            """
            
            async with self.neo4j_driver.session() as session:
                await session.run(query, {
                    "document_id": document_id,
                    "chunk_id": chunk_id,
                    "chunk_index": i,
                    "content": chunk_content
                })
        
        return chunk_ids
    
    async def _extract_entities_and_relations(
        self, 
        chunk_content: str, 
        ontology_id: Optional[str],
        chunk_id: str,
        chunk_index: int
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Extract entities and relations from chunk using LLM"""
        
        # Get ontology schema if available
        ontology_schema = await self._get_ontology_schema(ontology_id) if ontology_id else None
        
        # Prepare extraction prompt
        system_prompt = self._build_extraction_prompt(ontology_schema)
        
        try:
            response = await self.openai_client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Extract entities and relations from this text:\n\n{chunk_content}"}
                ],
                temperature=0.1,
                max_tokens=2000
            )
            
            # Parse the response (expecting JSON format)
            import json
            extraction_result = json.loads(response.choices[0].message.content)
            
            entities = []
            for entity_data in extraction_result.get("entities", []):
                entities.append({
                    "name": entity_data["name"],
                    "type": entity_data["type"],
                    "description": entity_data.get("description", ""),
                    "confidence": entity_data.get("confidence", 0.8),
                    "chunk_id": chunk_id,
                    "chunk_index": chunk_index,
                    "attributes": entity_data.get("attributes", {})
                })
            
            relations = []
            for relation_data in extraction_result.get("relations", []):
                relations.append({
                    "source_entity": relation_data["source"],
                    "target_entity": relation_data["target"],
                    "relation_type": relation_data["type"],
                    "description": relation_data.get("description", ""),
                    "confidence": relation_data.get("confidence", 0.8),
                    "chunk_id": chunk_id,
                    "attributes": relation_data.get("attributes", {})
                })
            
            return entities, relations
            
        except Exception as e:
            logger.error(f"Error in entity extraction: {str(e)}")
            return [], []
    
    def _build_extraction_prompt(self, ontology_schema: Optional[Dict[str, Any]]) -> str:
        """Build prompt for entity and relation extraction"""
        
        base_prompt = """
        You are an expert knowledge graph extraction system. Your task is to extract entities and relations from text.
        
        Return your response as a JSON object with this structure:
        {
            "entities": [
                {
                    "name": "entity name",
                    "type": "entity type",
                    "description": "brief description",
                    "confidence": 0.9,
                    "attributes": {}
                }
            ],
            "relations": [
                {
                    "source": "source entity name",
                    "target": "target entity name", 
                    "type": "relation type",
                    "description": "relation description",
                    "confidence": 0.8,
                    "attributes": {}
                }
            ]
        }
        
        Guidelines:
        - Extract only factual, verifiable entities and relations
        - Use clear, normalized entity names
        - Provide confidence scores between 0 and 1
        - Include relevant attributes when available
        """
        
        if ontology_schema:
            ontology_guidance = f"""
            
            Use this ontology schema when possible:
            Entity Types: {', '.join(ontology_schema.get('entity_types', []))}
            Relation Types: {', '.join(ontology_schema.get('relation_types', []))}
            
            Try to map extracted entities and relations to these predefined types.
            """
            base_prompt += ontology_guidance
        
        return base_prompt
    
    async def _get_ontology_schema(self, ontology_id: str) -> Optional[Dict[str, Any]]:
        """Get ontology schema from database"""
        
        query = """
        MATCH (o:Ontology {id: $ontology_id})
        RETURN o.schema as schema
        """
        
        async with self.neo4j_driver.session() as session:
            result = await session.run(query, {"ontology_id": ontology_id})
            record = await result.single()
            return record["schema"] if record else None
    
    async def _deduplicate_entities(
        self, 
        entities: List[Dict[str, Any]], 
        user_id: str
    ) -> List[Dict[str, Any]]:
        """Deduplicate entities using similarity matching"""
        
        if not entities:
            return []
        
        # Group entities by type for more efficient comparison
        entities_by_type = {}
        for entity in entities:
            entity_type = entity["type"]
            if entity_type not in entities_by_type:
                entities_by_type[entity_type] = []
            entities_by_type[entity_type].append(entity)
        
        resolved_entities = []
        
        for entity_type, type_entities in entities_by_type.items():
            # Simple name-based deduplication
            entity_map = {}
            
            for entity in type_entities:
                name_key = entity["name"].lower().strip()
                
                if name_key in entity_map:
                    # Merge with existing entity
                    existing = entity_map[name_key]
                    # Keep entity with higher confidence
                    if entity["confidence"] > existing["confidence"]:
                        entity_map[name_key] = entity
                else:
                    entity_map[name_key] = entity
            
            resolved_entities.extend(entity_map.values())
        
        return resolved_entities
    
    async def _create_entity_nodes(
        self, 
        entities: List[Dict[str, Any]], 
        user_id: str, 
        ontology_id: Optional[str]
    ) -> Dict[str, str]:
        """Create entity nodes and return name->id mapping"""
        
        entity_mapping = {}
        
        for entity in entities:
            entity_id = f"entity_{hash(entity['name'] + entity['type'] + user_id)}"
            entity_mapping[entity["name"]] = entity_id
            
            query = """
            CREATE (e:Entity {
                id: $entity_id,
                name: $name,
                type: $type,
                description: $description,
                confidence: $confidence,
                user_id: $user_id,
                ontology_id: $ontology_id,
                attributes: $attributes,
                created_at: datetime()
            })
            """
            
            async with self.neo4j_driver.session() as session:
                await session.run(query, {
                    "entity_id": entity_id,
                    "name": entity["name"],
                    "type": entity["type"],
                    "description": entity["description"],
                    "confidence": entity["confidence"],
                    "user_id": user_id,
                    "ontology_id": ontology_id,
                    "attributes": entity["attributes"]
                })
        
        return entity_mapping
    
    async def _create_relations(
        self, 
        relations: List[Dict[str, Any]], 
        entity_mapping: Dict[str, str]
    ) -> int:
        """Create relation edges between entities"""
        
        relations_created = 0
        
        for relation in relations:
            source_name = relation["source_entity"]
            target_name = relation["target_entity"]
            
            if source_name not in entity_mapping or target_name not in entity_mapping:
                continue
            
            source_id = entity_mapping[source_name]
            target_id = entity_mapping[target_name]
            
            query = """
            MATCH (source:Entity {id: $source_id}), (target:Entity {id: $target_id})
            CREATE (source)-[:RELATED_TO {
                relation_type: $relation_type,
                description: $description,
                confidence: $confidence,
                attributes: $attributes,
                created_at: datetime()
            }]->(target)
            """
            
            async with self.neo4j_driver.session() as session:
                await session.run(query, {
                    "source_id": source_id,
                    "target_id": target_id,
                    "relation_type": relation["relation_type"],
                    "description": relation["description"],
                    "confidence": relation["confidence"],
                    "attributes": relation["attributes"]
                })
            
            relations_created += 1
        
        return relations_created
    
    async def _create_extraction_relationships(
        self, 
        entities: List[Dict[str, Any]], 
        entity_mapping: Dict[str, str]
    ):
        """Create relationships from entities to their source chunks"""
        
        for entity in entities:
            entity_id = entity_mapping[entity["name"]]
            chunk_id = entity["chunk_id"]
            
            query = """
            MATCH (e:Entity {id: $entity_id}), (c:Chunk {id: $chunk_id})
            CREATE (e)-[:EXTRACTED_FROM {
                confidence: $confidence,
                chunk_index: $chunk_index,
                extraction_method: 'llm_extraction',
                created_at: datetime()
            }]->(c)
            CREATE (c)-[:MENTIONS {
                frequency: 1,
                confidence: $confidence
            }]->(e)
            """
            
            async with self.neo4j_driver.session() as session:
                await session.run(query, {
                    "entity_id": entity_id,
                    "chunk_id": chunk_id,
                    "confidence": entity["confidence"],
                    "chunk_index": entity["chunk_index"]
                })

# Standalone function for running the pipeline
async def run_ingestion_pipeline(
    document_id: str,
    content: str,
    filename: str,
    user_id: str,
    ontology_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Run the complete knowledge graph ingestion pipeline.
    """
    
    pipeline = KnowledgeGraphIngestionPipeline()
    
    try:
        stats = await pipeline.process_document(
            document_id=document_id,
            content=content,
            filename=filename,
            user_id=user_id,
            ontology_id=ontology_id
        )
        return stats
    finally:
        await pipeline.close()