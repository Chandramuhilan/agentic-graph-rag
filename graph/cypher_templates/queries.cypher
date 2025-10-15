# Cypher Query Templates for Agentic RAG System

## Entity Queries

### Find entities by type
```cypher
MATCH (e:Entity {user_id: $user_id, type: $entity_type})
RETURN e
ORDER BY e.name
SKIP $skip LIMIT $limit
```

### Find entities by name pattern
```cypher
MATCH (e:Entity {user_id: $user_id})
WHERE e.name CONTAINS $name_pattern
RETURN e
ORDER BY e.confidence DESC
SKIP $skip LIMIT $limit
```

### Get entity with relationships
```cypher
MATCH (e:Entity {id: $entity_id, user_id: $user_id})
OPTIONAL MATCH (e)-[r1:RELATED_TO]->(related:Entity)
OPTIONAL MATCH (e)<-[r2:RELATED_TO]-(incoming:Entity)
RETURN e, 
       collect(DISTINCT {rel: r1, entity: related}) as outgoing,
       collect(DISTINCT {rel: r2, entity: incoming}) as incoming
```

### Find similar entities
```cypher
MATCH (e1:Entity {id: $entity_id, user_id: $user_id})-[s:SIMILAR_TO]-(e2:Entity)
RETURN e2, s.similarity_score as score
ORDER BY score DESC
LIMIT $limit
```

## Relationship Queries

### Find all relationships of specific type
```cypher
MATCH (source:Entity {user_id: $user_id})-[r:RELATED_TO {relation_type: $relation_type}]->(target:Entity)
RETURN source, r, target
ORDER BY r.confidence DESC
SKIP $skip LIMIT $limit
```

### Find paths between entities
```cypher
MATCH (start:Entity {id: $start_id, user_id: $user_id}), 
      (end:Entity {id: $end_id, user_id: $user_id})
MATCH path = shortestPath((start)-[*1..$max_depth]-(end))
RETURN path, length(path) as path_length
ORDER BY path_length
LIMIT $limit
```

### Find entity neighborhoods
```cypher
MATCH (center:Entity {id: $entity_id, user_id: $user_id})
MATCH (center)-[r*1..$depth]-(neighbor:Entity)
RETURN center, neighbor, r
LIMIT $limit
```

## Document and Chunk Queries

### Find chunks containing entity
```cypher
MATCH (e:Entity {id: $entity_id, user_id: $user_id})-[:EXTRACTED_FROM]->(c:Chunk)
MATCH (c)<-[:CONTAINS]-(d:Document)
RETURN c, d
ORDER BY c.chunk_index
```

### Find entities co-occurring in chunks
```cypher
MATCH (e1:Entity {id: $entity_id, user_id: $user_id})-[:MENTIONS]-(c:Chunk)-[:MENTIONS]-(e2:Entity)
WHERE e1.id <> e2.id
RETURN e2, count(c) as co_occurrences, collect(c.id) as chunk_ids
ORDER BY co_occurrences DESC
LIMIT $limit
```

### Get document statistics
```cypher
MATCH (d:Document {user_id: $user_id})-[:CONTAINS]->(c:Chunk)
OPTIONAL MATCH (c)-[:MENTIONS]->(e:Entity)
RETURN d.id as document_id,
       d.filename as filename,
       count(DISTINCT c) as chunk_count,
       count(DISTINCT e) as entity_count
ORDER BY d.created_at DESC
```

## Search and Retrieval Queries

### Semantic search by entity types
```cypher
MATCH (e:Entity {user_id: $user_id})
WHERE e.type IN $entity_types
AND (e.name CONTAINS $query OR e.description CONTAINS $query)
RETURN e, 
       CASE 
         WHEN e.name CONTAINS $query THEN 2.0
         WHEN e.description CONTAINS $query THEN 1.0
         ELSE 0.5
       END as relevance_score
ORDER BY relevance_score DESC, e.confidence DESC
LIMIT $limit
```

### Find related content for query expansion
```cypher
MATCH (e:Entity {user_id: $user_id})
WHERE e.name CONTAINS $query
MATCH (e)-[:RELATED_TO*1..2]-(related:Entity)
RETURN DISTINCT related.name as related_term, 
       related.type as entity_type,
       count(*) as frequency
ORDER BY frequency DESC
LIMIT $limit
```

### Graph traversal for context
```cypher
MATCH (start:Entity {user_id: $user_id})
WHERE start.name IN $seed_entities
MATCH (start)-[r:RELATED_TO*1..$max_hops]->(context:Entity)
WHERE r.confidence > $min_confidence
RETURN DISTINCT context, 
       avg([rel in r | rel.confidence]) as avg_confidence,
       length(r) as distance
ORDER BY avg_confidence DESC, distance ASC
LIMIT $limit
```

## Analytics Queries

### Entity type distribution
```cypher
MATCH (e:Entity {user_id: $user_id})
RETURN e.type as entity_type, 
       count(*) as count,
       avg(e.confidence) as avg_confidence
ORDER BY count DESC
```

### Relationship type analysis
```cypher
MATCH (source:Entity {user_id: $user_id})-[r:RELATED_TO]->(target:Entity)
RETURN r.relation_type as relation_type,
       count(*) as count,
       avg(r.confidence) as avg_confidence,
       source.type as source_type,
       target.type as target_type
ORDER BY count DESC
```

### Document coverage analysis
```cypher
MATCH (d:Document {user_id: $user_id})-[:CONTAINS]->(c:Chunk)
OPTIONAL MATCH (c)-[:MENTIONS]->(e:Entity)
RETURN d.id as document_id,
       d.filename as filename,
       count(DISTINCT c) as total_chunks,
       count(DISTINCT e) as chunks_with_entities,
       CASE count(DISTINCT c) 
         WHEN 0 THEN 0.0 
         ELSE toFloat(count(DISTINCT e)) / count(DISTINCT c) 
       END as coverage_ratio
ORDER BY coverage_ratio DESC
```

### Ontology compliance check
```cypher
MATCH (o:Ontology {user_id: $user_id})-[:FOLLOWS_SCHEMA]-(e:Entity)
WITH o, 
     count(e) as compliant_entities,
     o.schema as schema_def
MATCH (all_e:Entity {user_id: $user_id, ontology_id: o.id})
RETURN o.name as ontology_name,
       count(all_e) as total_entities,
       compliant_entities,
       toFloat(compliant_entities) / count(all_e) as compliance_ratio
ORDER BY compliance_ratio DESC
```

## Maintenance Queries

### Clean up orphaned entities
```cypher
MATCH (e:Entity {user_id: $user_id})
WHERE NOT (e)-[:EXTRACTED_FROM]->(:Chunk)
AND NOT (e)-[:RELATED_TO]-(:Entity)
AND NOT (e)<-[:RELATED_TO]-(:Entity)
RETURN count(e) as orphaned_count
```

### Update entity confidence scores
```cypher
MATCH (e:Entity {user_id: $user_id})-[r:EXTRACTED_FROM]->(c:Chunk)
WITH e, avg(r.confidence) as avg_extraction_confidence
SET e.confidence = avg_extraction_confidence
RETURN count(e) as updated_entities
```

### Merge duplicate entities
```cypher
MATCH (e1:Entity {user_id: $user_id}), (e2:Entity {user_id: $user_id})
WHERE e1.id < e2.id 
AND e1.name = e2.name 
AND e1.type = e2.type
WITH e1, e2
MATCH (e2)-[r]->(other)
CREATE (e1)-[new_r:RELATED_TO]->(other)
SET new_r = properties(r)
WITH e1, e2
MATCH (other)-[r]->(e2)
CREATE (other)-[new_r:RELATED_TO]->(e1)  
SET new_r = properties(r)
WITH e1, e2
DETACH DELETE e2
RETURN count(*) as merged_entities
```