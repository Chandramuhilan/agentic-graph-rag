# Knowledge Graph Schema for Agentic RAG System

## Node Types

### Document
- Properties:
  - id (string, unique): Document identifier
  - filename (string): Original filename
  - content_type (string): MIME type
  - size (integer): File size in bytes
  - user_id (string): Owner user ID
  - created_at (datetime): Upload timestamp
  - updated_at (datetime): Last modification
  - ontology_id (string, optional): Associated ontology

### Chunk
- Properties:
  - id (string, unique): Chunk identifier
  - document_id (string): Parent document ID
  - chunk_index (integer): Position in document
  - content (text): Text content
  - char_start (integer): Starting character position
  - char_end (integer): Ending character position
  - embedding_id (string): Vector embedding reference
  - created_at (datetime): Creation timestamp

### Entity
- Properties:
  - id (string, unique): Entity identifier
  - name (string): Entity name/label
  - type (string): Entity type from ontology
  - description (text, optional): Entity description
  - confidence (float): Extraction confidence score
  - user_id (string): Owner user ID
  - ontology_id (string): Source ontology
  - attributes (map): Custom attributes based on ontology
  - created_at (datetime): Creation timestamp
  - updated_at (datetime): Last modification

### Ontology
- Properties:
  - id (string, unique): Ontology identifier
  - name (string): Ontology name
  - description (text): Ontology description
  - version (integer): Version number
  - user_id (string): Owner user ID
  - schema (json): Ontology definition
  - created_at (datetime): Creation timestamp
  - updated_at (datetime): Last modification

### User
- Properties:
  - id (string, unique): User identifier
  - username (string): Username
  - email (string): Email address
  - created_at (datetime): Registration timestamp
  - last_login (datetime): Last login timestamp

## Relationship Types

### CONTAINS
- From: Document
- To: Chunk
- Properties:
  - order (integer): Chunk order in document

### EXTRACTED_FROM
- From: Entity
- To: Chunk
- Properties:
  - confidence (float): Extraction confidence
  - char_start (integer): Start position in chunk
  - char_end (integer): End position in chunk
  - extraction_method (string): Method used for extraction

### MENTIONS
- From: Chunk
- To: Entity
- Properties:
  - frequency (integer): Number of mentions
  - first_occurrence (integer): First character position
  - confidence (float): Mention confidence

### RELATED_TO
- From: Entity
- To: Entity
- Properties:
  - relation_type (string): Type from ontology
  - confidence (float): Relation confidence
  - description (text, optional): Relation description
  - attributes (map): Custom relation attributes
  - source_chunk_ids (list): Supporting chunks

### SIMILAR_TO
- From: Entity
- To: Entity
- Properties:
  - similarity_score (float): Similarity score (0-1)
  - similarity_method (string): Method used for similarity

### PART_OF
- From: Entity
- To: Entity
- Properties:
  - part_type (string): Type of part relationship

### OWNS
- From: User
- To: Document
- Properties:
  - access_level (string): Access permissions

### CREATED
- From: User
- To: Ontology
- Properties:
  - role (string): Creator role

### FOLLOWS_SCHEMA
- From: Entity
- To: Ontology
- Properties:
  - compliance_score (float): Schema compliance

## Indexes

### Primary Indexes
```cypher
CREATE CONSTRAINT entity_id_unique IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE;
CREATE CONSTRAINT document_id_unique IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE;
CREATE CONSTRAINT chunk_id_unique IF NOT EXISTS FOR (c:Chunk) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT ontology_id_unique IF NOT EXISTS FOR (o:Ontology) REQUIRE o.id IS UNIQUE;
CREATE CONSTRAINT user_id_unique IF NOT EXISTS FOR (u:User) REQUIRE u.id IS UNIQUE;
```

### Search Indexes
```cypher
CREATE INDEX entity_name_text IF NOT EXISTS FOR (e:Entity) ON (e.name);
CREATE INDEX entity_type_index IF NOT EXISTS FOR (e:Entity) ON (e.type);
CREATE INDEX document_filename_index IF NOT EXISTS FOR (d:Document) ON (d.filename);
CREATE INDEX chunk_content_text IF NOT EXISTS FOR (c:Chunk) ON (c.content);
CREATE INDEX user_username_index IF NOT EXISTS FOR (u:User) ON (u.username);
```

### Composite Indexes
```cypher
CREATE INDEX entity_user_type IF NOT EXISTS FOR (e:Entity) ON (e.user_id, e.type);
CREATE INDEX document_user_created IF NOT EXISTS FOR (d:Document) ON (d.user_id, d.created_at);
CREATE INDEX chunk_document_index IF NOT EXISTS FOR (c:Chunk) ON (c.document_id, c.chunk_index);
```

## Common Query Patterns

### Find entities by type for user
```cypher
MATCH (u:User {id: $user_id})-[:OWNS]->(d:Document)-[:CONTAINS]->(c:Chunk)-[:MENTIONS]->(e:Entity {type: $entity_type})
RETURN DISTINCT e
```

### Find related entities with shortest path
```cypher
MATCH (e1:Entity {id: $entity1_id}), (e2:Entity {id: $entity2_id})
MATCH path = shortestPath((e1)-[*..5]-(e2))
RETURN path
```

### Find entities co-occurring in documents
```cypher
MATCH (e1:Entity)-[:MENTIONS]-(c:Chunk)-[:MENTIONS]-(e2:Entity)
WHERE e1.id <> e2.id AND e1.user_id = $user_id
RETURN e1, e2, count(c) as co_occurrences
ORDER BY co_occurrences DESC
```