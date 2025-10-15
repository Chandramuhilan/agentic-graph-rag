# System Architecture

**Technical Deep-Dive into the Agentic Graph RAG System**

This document provides a comprehensive technical overview of the system architecture, design decisions, and implementation details.

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Architecture Layers](#architecture-layers)
3. [Agent System](#agent-system)
4. [Data Pipeline](#data-pipeline)
5. [Retrieval Strategies](#retrieval-strategies)
6. [Knowledge Graph](#knowledge-graph)
7. [Quality Assurance](#quality-assurance)
8. [Scalability & Performance](#scalability--performance)

---

## System Overview

### Core Philosophy

The Agentic Graph RAG system represents a novel approach to information retrieval that combines three powerful paradigms:

1. **Graph-Based Knowledge Representation**: Structured relationships captured in knowledge graphs
2. **Semantic Vector Search**: Dense embeddings for similarity-based retrieval
3. **Agentic Intelligence**: Multi-agent coordination for adaptive query processing

### Design Principles

- **Modularity**: Each component is independently deployable and testable
- **Adaptability**: Dynamic strategy selection based on query characteristics
- **Quality**: Zero-tolerance validation ensuring precision ≥ 0.85
- **Scalability**: Horizontal scaling across all service layers
- **Observability**: Comprehensive metrics and tracing throughout

### Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | Next.js 14, TypeScript, React Flow | Interactive UI and visualization |
| **Backend** | FastAPI, Python 3.11+ | API server and orchestration |
| **Agents** | LangChain, GPT-4 | Intelligent decision-making |
| **Graph DB** | Neo4j 5.0, AWS Neptune | Knowledge graph storage |
| **Vector DB** | Pinecone | Semantic search index |
| **Cache** | Redis 7 | Session and query caching |
| **Queue** | Celery, RabbitMQ | Async task processing |
| **Metadata** | PostgreSQL 15 | Relational data storage |
| **Monitoring** | Prometheus, Grafana | Metrics and dashboards |

---

## Architecture Layers

### Layer 1: User Interface

**Technologies**: Next.js 14, TypeScript, TailwindCSS, React Flow

The frontend provides:
- **Document Upload**: Drag-and-drop interface with progress tracking
- **Query Interface**: Natural language input with streaming responses
- **Ontology Editor**: Visual graph-based schema management using React Flow
- **Results Visualization**: Interactive display of sources and reasoning traces
- **Dashboard**: Real-time system metrics and analytics

**Key Features**:
- Server-side rendering for SEO and performance
- Real-time updates via WebSocket connections
- Responsive design for mobile and desktop
- Accessibility compliance (WCAG 2.1 AA)

### Layer 2: API Gateway

**Technologies**: FastAPI, Pydantic, OAuth2

The API layer provides:
- **RESTful Endpoints**: Standard HTTP verbs for all operations
- **Authentication**: JWT-based auth with refresh tokens
- **Rate Limiting**: Token bucket algorithm for fair usage
- **Request Validation**: Pydantic models for type safety
- **API Documentation**: Auto-generated OpenAPI/Swagger docs

**Endpoint Structure**:
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 2. ENTITY & RELATION EXTRACTION (LLM-powered)                        │
│    ├─ Identify entities (Person, Organization, Location, Concept)   │
│    ├─ Extract relationships (WORKS_AT, LOCATED_IN, RELATED_TO)      │
│    └─ Structure as graph triples (entity1, relation, entity2)       │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 3. ENTITY RESOLUTION (Deduplication)                                 │
│    ├─ Fuzzy Name Matching (SequenceMatcher, acronyms)               │
│    ├─ Semantic Similarity (embedding cosine similarity)             │
│    ├─ Attribute Comparison (type, properties)                       │
│    ├─ Combined Scoring (weighted: 0.4 fuzzy + 0.4 semantic + 0.2)   │
│    └─ Merge duplicates, create aliases, assign confidence scores    │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 4. EMBEDDING GENERATION                                              │
│    ├─ Generate embeddings (OpenAI text-embedding-3-large, 3072-dim) │
│    ├─ Store in Pinecone with metadata                               │
│    └─ Index for fast similarity search                              │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 5. KNOWLEDGE GRAPH CONSTRUCTION                                      │
│    ├─ Create nodes (entities with properties)                       │
│    ├─ Create relationships (edges with weights)                     │
│    ├─ Store in Neo4j (Cypher) OR AWS Neptune (Gremlin)              │
│    └─ Update ontology version if schema changes                     │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 6. METADATA PERSISTENCE                                              │
│    ├─ Store document metadata in PostgreSQL                         │
│    ├─ Link to graph nodes and vector IDs                            │
│    └─ Create audit trail                                            │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Agentic Query Processing Flow

```
 USER ASKS QUESTION: "Who works at Microsoft and knows Python?"
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ CLASSIFIER AGENT (GPT-4)                                             │
│  Analyzes query intent and complexity                                │
│  Output: {                                                           │
│    "query_type": "entity_search",                                    │
│    "complexity": "medium",                                           │
│    "requires_graph": true,                                           │
│    "requires_vector": false,                                         │
│    "entities": ["Microsoft", "Python"]                               │
│  }                                                                   │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ PLANNER AGENT (GPT-4)                                                │
│  Creates execution strategy                                          │
│  Output: {                                                           │
│    "strategy": "graph_traversal",                                    │
│    "steps": [                                                        │
│      "1. Find 'Microsoft' organization node",                        │
│      "2. Traverse WORKS_AT relationships to find people",            │
│      "3. Filter by KNOWS_SKILL -> 'Python'",                         │
│      "4. Return person nodes with properties"                        │
│    ],                                                                │
│    "graph_query_needed": true                                        │
│  }                                                                   │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ QUERY GENERATOR (LLM-powered)                                        │
│  Converts natural language to graph query                            │
│                                                                      │
│  IF Neo4j (Cypher):                                                  │
│    MATCH (org:Organization {name: 'Microsoft'})                      │
│    <-[:WORKS_AT]-(person:Person)                                     │
│    -[:KNOWS_SKILL]->(skill:Skill {name: 'Python'})                  │
│    RETURN person                                                     │
│                                                                      │
│  IF Neptune (Gremlin):                                               │
│    g.V().hasLabel('Organization').has('name', 'Microsoft')           │
│     .in('WORKS_AT')                                                  │
│     .out('KNOWS_SKILL')                                              │
│     .has('name', 'Python')                                           │
│     .path()                                                          │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ RETRIEVER AGENT                                                      │
│  Executes retrieval strategy                                         │
│  ├─ Execute graph query (Neo4j/Neptune)                              │
│  ├─ Optionally: Vector similarity search (Pinecone)                  │
│  ├─ Optionally: Full-text search (PostgreSQL)                        │
│  └─ Merge results with provenance tracking                           │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ RERANKER AGENT (GPT-4)                                               │
│  Ranks and filters results                                           │
│  ├─ Relevance scoring                                                │
│  ├─ Confidence filtering                                             │
│  ├─ Result deduplication                                             │
│  └─ Format for user presentation                                     │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ RESPONSE FORMATTER                                                   │
│  {                                                                   │
│    "answer": "Found 5 people at Microsoft who know Python",          │
│    "results": [ ... ],                                               │
│    "provenance": {                                                   │
│      "query_type": "graph_traversal",                                │
│      "execution_time_ms": 234,                                       │
│      "sources": ["graph", "metadata"],                               │
│      "reasoning_chain": [ ... ]                                      │
│    }                                                                 │
│  }                                                                   │
└──────────────────────────────────────────────────────────────────────┘
         │
         ▼
    USER RECEIVES ANSWER WITH PROVENANCE
```

---

## Graph Database Abstraction Layer

```
┌─────────────────────────────────────────────────────────────────────┐
│                  GraphDatabaseInterface (Abstract)                  │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │ - create_node(labels, properties)                             │  │
│  │ - get_node(node_id)                                           │  │
│  │ - update_node(node_id, properties)                            │  │
│  │ - delete_node(node_id)                                        │  │
│  │ - find_nodes(labels, properties, limit)                       │  │
│  │ - create_relationship(source, target, type, properties)       │  │
│  │ - get_relationships(node_id, direction, types)                │  │
│  │ - execute_query(query, parameters)                            │  │
│  │ - shortest_path(source, target, max_depth)                    │  │
│  │ - neighbors(node_id, depth)                                   │  │
│  │ - subgraph(node_ids, depth)                                   │  │
│  │ - get_schema()                                                │  │
│  │ + 30+ more methods...                                         │  │
│  └───────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
              │                                    │
              ▼                                    ▼
┌──────────────────────────┐      ┌──────────────────────────────────┐
│   Neo4jAdapter           │      │   NeptuneAdapter                 │
│   (Cypher-based)         │      │   (Gremlin-based)                │
│  ┌────────────────────┐  │      │  ┌────────────────────────────┐  │
│  │ - Neo4j Driver     │  │      │  │ - Gremlin Client           │  │
│  │ - Cypher queries   │  │      │  │ - Gremlin traversals       │  │
│  │ - Bolt protocol    │  │      │  │ - WebSocket connection     │  │
│  │ - APOC procedures  │  │      │  │ - IAM authentication       │  │
│  │ - Transactions     │  │      │  │ - Auto-commit mode         │  │
│  └────────────────────┘  │      │  └────────────────────────────┘  │
└──────────────────────────┘      └──────────────────────────────────┘
              │                                    │
              └────────────────┬───────────────────┘
                               ▼
                    ┌──────────────────────┐
                    │ GraphDatabaseFactory │
                    │  (Factory Pattern)   │
                    │                      │
                    │ Config:              │
                    │ GRAPH_DB_TYPE=neo4j  │
                    │      or              │
                    │ GRAPH_DB_TYPE=neptune│
                    └──────────────────────┘
```

**Benefits:**
- ✅ Switch between Neo4j and Neptune without code changes
- ✅ Consistent API across different graph databases
- ✅ Easy to add new graph database implementations
- ✅ Query language abstraction (Cypher vs Gremlin)
- ✅ Production-ready for multi-cloud deployments

---

## Entity Resolution Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                    ENTITY RESOLUTION PIPELINE                       │
└─────────────────────────────────────────────────────────────────────┘

INPUT: Newly extracted entities from document processing
  │
  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 1. NORMALIZATION                                                    │
│    ├─ Convert to lowercase                                          │
│    ├─ Remove special characters                                     │
│    ├─ Trim whitespace                                               │
│    └─ Standardize format                                            │
│    Example: "Microsoft Corp." → "microsoft corp"                    │
└─────────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 2. CANDIDATE GENERATION                                             │
│    Query existing entities that might be duplicates:                │
│    ├─ Same entity type                                              │
│    ├─ Similar name (prefix match, substring)                        │
│    └─ Return top N candidates                                       │
└─────────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 3. SIMILARITY SCORING (Multi-Method)                                │
│                                                                     │
│    ┌─────────────────────────────────────────────────────────────┐ │
│    │ A. FUZZY NAME MATCHING (Weight: 0.4)                        │ │
│    │    - SequenceMatcher ratio                                  │ │
│    │    - Acronym detection ("ML" = "Machine Learning")          │ │
│    │    - Common word overlap                                    │ │
│    │    Example: "Microsoft" vs "MS" → 0.85                      │ │
│    └─────────────────────────────────────────────────────────────┘ │
│                                                                     │
│    ┌─────────────────────────────────────────────────────────────┐ │
│    │ B. SEMANTIC SIMILARITY (Weight: 0.4)                        │ │
│    │    - Generate embeddings for entity names/descriptions      │ │
│    │    - Calculate cosine similarity                            │ │
│    │    - Capture semantic relationships                         │ │
│    │    Example: "AI" vs "Artificial Intelligence" → 0.92        │ │
│    └─────────────────────────────────────────────────────────────┘ │
│                                                                     │
│    ┌─────────────────────────────────────────────────────────────┐ │
│    │ C. ATTRIBUTE COMPARISON (Weight: 0.2)                       │ │
│    │    - Compare entity attributes (location, type, etc.)       │ │
│    │    - Exact match bonuses                                    │ │
│    │    Example: Same location → +0.1 score                      │ │
│    └─────────────────────────────────────────────────────────────┘ │
│                                                                     │
│    COMBINED SCORE = 0.4×fuzzy + 0.4×semantic + 0.2×attribute       │
└─────────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 4. DUPLICATE DETECTION                                              │
│    If combined_score > threshold (default: 0.85):                   │
│      → DUPLICATE FOUND                                              │
│    Else:                                                            │
│      → NEW ENTITY                                                   │
└─────────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 5. ENTITY MERGING (For duplicates)                                  │
│    ├─ Keep canonical entity (higher confidence)                     │
│    ├─ Merge attributes (union of properties)                        │
│    ├─ Create aliases list (all name variations)                     │
│    ├─ Transfer relationships to canonical entity                    │
│    ├─ Store confidence scores                                       │
│    └─ Create provenance trail                                       │
│                                                                     │
│    Example:                                                         │
│      Canonical: {                                                   │
│        id: "org_123",                                               │
│        name: "Microsoft Corporation",                               │
│        aliases: ["Microsoft", "MS", "Microsoft Corp"],              │
│        type: "Organization",                                        │
│        confidence: 0.95                                             │
│      }                                                              │
└─────────────────────────────────────────────────────────────────────┘
  │
  ▼
OUTPUT: High-quality, deduplicated knowledge graph
```

---

## Ontology Versioning System

```
┌─────────────────────────────────────────────────────────────────────┐
│                    ONTOLOGY VERSION TIMELINE                        │
└─────────────────────────────────────────────────────────────────────┘

v20240101_120000 (Initial)          v20240115_143000            v20240201_091500 (Active)
      │                                    │                            │
      │  Entities: [Person, Org]           │  + Added: Location         │  + Added: Skill
      │  Relations: [WORKS_AT]             │  + Added: LOCATED_IN       │  + Modified: Person
      │                                    │  + Modified: WORKS_AT      │    (added 'email')
      └────────────────────────────────────┴────────────────────────────┘

DATABASE SCHEMA:
┌───────────────────────────────────────────────────────────────────┐
│ OntologyVersion (PostgreSQL)                                      │
├───────────────────────────────────────────────────────────────────┤
│ - id (PK)                                                         │
│ - version (unique, e.g., "v20240201_091500")                      │
│ - parent_version (FK to previous version)                         │
│ - created_at (timestamp)                                          │
│ - created_by (user ID)                                            │
│ - entities (JSON: list of entity definitions)                     │
│ - relations (JSON: list of relation definitions)                  │
│ - attributes (JSON: attribute schemas)                            │
│ - changes (JSON: diff from parent)                                │
│ - change_summary (text: human-readable summary)                   │
│ - is_active (boolean: currently active version?)                  │
│ - description (text: version notes)                               │
│ - tags (JSON: version tags)                                       │
└───────────────────────────────────────────────────────────────────┘

VERSION OPERATIONS:

1. CREATE VERSION
   ├─ Auto-generate version ID (timestamp-based)
   ├─ Calculate diff from parent version
   ├─ Generate change summary
   ├─ Set as active, deactivate previous
   └─ Store in PostgreSQL

2. DIFF VERSIONS
   ├─ Load two versions
   ├─ Compare entities, relations, attributes
   ├─ Generate unified diff text
   └─ Return change list with types

3. ACTIVATE VERSION (Rollback/Rollforward)
   ├─ Load target version
   ├─ Deactivate all other versions
   ├─ Set target as active
   └─ Apply to graph database schema

4. VERSION HISTORY
   ├─ Start from current version
   ├─ Follow parent_version links
   ├─ Build chronological history
   └─ Return full lineage

CHANGE TYPES:
  - entity_added
  - entity_removed
  - entity_modified
  - relation_added
  - relation_removed
  - relation_modified
  - attribute_added
  - attribute_removed
  - attribute_modified
```

---

## Deployment Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        PRODUCTION DEPLOYMENT                        │
└─────────────────────────────────────────────────────────────────────┘

DOCKER COMPOSE STACK:
┌──────────────────────────────────────────────────────────────────────┐
│  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐    │
│  │ Frontend   │  │ Backend    │  │ Celery     │  │ Celery Beat│    │
│  │ (Next.js)  │  │ (FastAPI)  │  │ Worker     │  │ (Scheduler)│    │
│  │ Port: 3000 │  │ Port: 8000 │  │ (Async)    │  │            │    │
│  └────────────┘  └────────────┘  └────────────┘  └────────────┘    │
└──────────────────────────────────────────────────────────────────────┘

DATABASE LAYER:
┌──────────────────────────────────────────────────────────────────────┐
│  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐    │
│  │ PostgreSQL │  │ Neo4j      │  │ Redis      │  │ Pinecone   │    │
│  │ Port: 5432 │  │ Port: 7687 │  │ Port: 6379 │  │ (Cloud)    │    │
│  └────────────┘  └────────────┘  └────────────┘  └────────────┘    │
└──────────────────────────────────────────────────────────────────────┘

MONITORING:
┌──────────────────────────────────────────────────────────────────────┐
│  ┌────────────┐  ┌────────────┐                                     │
│  │ Prometheus │  │ Grafana    │                                     │
│  │ Port: 9090 │  │ Port: 3001 │                                     │
│  └────────────┘  └────────────┘                                     │
└──────────────────────────────────────────────────────────────────────┘

CLOUD ALTERNATIVES:
┌──────────────────────────────────────────────────────────────────────┐
│  Graph DB:  Neo4j Aura (Cloud)  OR  AWS Neptune (Managed)           │
│  Vector DB: Pinecone (Cloud)    OR  Weaviate (Self-hosted)          │
│  Compute:   AWS ECS/EKS         OR  Google Cloud Run                │
│  Storage:   AWS S3              OR  Azure Blob Storage               │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Key Features

### 1. Multi-Agent System
- **Classifier Agent**: Analyzes query intent and complexity
- **Planner Agent**: Creates optimal execution strategies
- **Retriever Agent**: Executes hybrid retrieval (graph + vector)
- **Reranker Agent**: Ranks and filters results by relevance

### 2. Entity Resolution
- **Fuzzy Matching**: Handle name variations and typos
- **Semantic Similarity**: Embedding-based duplicate detection
- **Intelligent Merging**: Combine entities, create aliases
- **Confidence Scoring**: Track resolution quality

### 3. Graph Database Abstraction
- **Unified Interface**: Switch between Neo4j and Neptune seamlessly
- **Query Language Support**: Cypher and Gremlin
- **Factory Pattern**: Easy configuration-based selection
- **Production-Ready**: Connection pooling, transactions, indexing

### 4. LLM-Powered Query Generation
- **Natural Language to Cypher/Gremlin**: Automatic conversion
- **Schema-Aware**: Uses graph schema for context
- **Query Optimization**: LLM-based performance improvements
- **Validation**: Syntax checking before execution

### 5. Ontology Versioning
- **Full History**: Track all schema changes
- **Diff Generation**: See exactly what changed
- **Rollback/Rollforward**: Activate any previous version
- **Change Auditing**: Complete provenance trail

---

## Data Flow Example

**Scenario**: User asks "Find all AI researchers at Stanford"

```
1. USER QUERY → Classifier Agent
   Output: { type: "entity_search", complexity: "medium", needs_graph: true }

2. Classifier → Planner Agent  
   Output: {
     strategy: "graph_traversal",
     steps: [
       "Find 'Stanford' organization",
       "Get people with WORKS_AT relationship",
       "Filter by RESEARCHES → 'AI' skill"
     ]
   }

3. Planner → Query Generator
   Output (Cypher):
     MATCH (org:Organization {name: 'Stanford'})
     <-[:WORKS_AT]-(person:Person)
     -[:RESEARCHES]->(field:Field {name: 'AI'})
     RETURN person

4. Query Generator → Graph DB (Neo4j/Neptune)
   Executes query, returns matched nodes

5. Graph Results → Retriever Agent
   Enriches with metadata from PostgreSQL

6. Retriever → Reranker Agent
   Scores by relevance, filters low confidence

7. Reranker → Response Formatter
   Output: {
     answer: "Found 12 AI researchers at Stanford",
     results: [...],
     provenance: {
       reasoning_chain: [...],
       execution_time: 234ms,
       sources: ["graph", "metadata"]
     }
   }

8. Response → USER INTERFACE
   Displays results with interactive graph visualization
```

---

## Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | Next.js 14, TypeScript, React Flow | UI, ontology editor |
| **Backend** | FastAPI, Python 3.11+ | API, async processing |
| **Graph DB** | Neo4j (Cypher) OR AWS Neptune (Gremlin) | Knowledge graph |
| **Vector DB** | Pinecone | Semantic search |
| **SQL DB** | PostgreSQL | Metadata, versioning |
| **Cache** | Redis | Session, query cache |
| **Queue** | Celery | Async tasks |
| **LLM** | OpenAI GPT-4 | Agents, query generation |
| **Embeddings** | OpenAI text-embedding-3-large | 3072-dim vectors |
| **Monitoring** | Prometheus, Grafana | Metrics, dashboards |
| **Containers** | Docker, Docker Compose | Orchestration |

---

## API Endpoints

### Document Management
- `POST /api/v1/documents/upload` - Upload and process document
- `GET /api/v1/documents` - List all documents
- `GET /api/v1/documents/{id}` - Get document details
- `DELETE /api/v1/documents/{id}` - Delete document

### Query
- `POST /api/v1/query` - Execute natural language query
- `POST /api/v1/query/generate` - Generate graph query
- `POST /api/v1/query/explain` - Explain query logic

### Graph
- `GET /api/v1/graph/nodes` - List nodes
- `POST /api/v1/graph/nodes` - Create node
- `GET /api/v1/graph/relationships` - List relationships
- `GET /api/v1/graph/schema` - Get graph schema
- `GET /api/v1/graph/subgraph` - Extract subgraph

### Ontology
- `POST /api/v1/ontology/versions` - Create new version
- `GET /api/v1/ontology/versions` - List versions
- `GET /api/v1/ontology/versions/{id}` - Get version details
- `POST /api/v1/ontology/versions/{id}/activate` - Activate version
- `GET /api/v1/ontology/versions/{v1}/diff/{v2}` - Diff versions

### Health
- `GET /api/health` - Overall health status
- `GET /api/health/graph` - Graph DB health
- `GET /api/health/vector` - Vector DB health

---

## Configuration

Environment variables (`.env`):
```bash
# Graph Database
GRAPH_DB_TYPE=neo4j           # or "neptune"
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password

# Neptune (optional)
NEPTUNE_ENDPOINT=your-neptune.region.neptune.amazonaws.com
NEPTUNE_PORT=8182
NEPTUNE_USE_IAM=false

# Vector Database
PINECONE_API_KEY=your-key
PINECONE_ENVIRONMENT=us-west1-gcp
PINECONE_INDEX_NAME=agentic-rag

# LLM
OPENAI_API_KEY=your-key
OPENAI_MODEL=gpt-4
EMBEDDING_MODEL=text-embedding-3-large

# PostgreSQL
DATABASE_URL=postgresql://user:password@localhost:5432/agentic_rag

# Redis
REDIS_URL=redis://localhost:6379
```

---

## Testing

```powershell
# Run all tests
pytest

# Run specific test
pytest tests/test_entity_resolution.py

# Coverage report
pytest --cov=app tests/
```

---

## Monitoring

Access monitoring dashboards:
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3001 (admin/admin)

Metrics tracked:
- Query latency
- Graph database performance
- Agent execution times
- Cache hit rates
- Entity resolution accuracy

---

## System Capabilities Summary

This architecture provides:

### Core Strengths
- **Adaptive Intelligence**: Multi-agent system with dynamic strategy selection
- **High Precision**: Zero-tolerance validation ensuring quality ≥ 0.85
- **Flexible Infrastructure**: Support for Neo4j and AWS Neptune
- **Iterative Improvement**: Query refinement until quality thresholds met
- **Advanced Filtering**: Complex logical expressions with metadata
- **Multi-Hop Reasoning**: Graph traversal up to 4 relationship hops
- **Real-Time Processing**: Streaming responses with provenance tracking
- **Production-Ready**: Comprehensive monitoring and scalability

### Technical Highlights
- **8 Retrieval Strategies**: From semantic search to full hybrid
- **5 Refinement Methods**: Progressive query improvement
- **10+ Filter Operators**: Complex metadata filtering
- **4-Hop Traversal**: Deep relationship exploration
- **3-Level Quality Checks**: Precision, confidence, relevance
- **Sub-second Performance**: Optimized for speed and accuracy

---

**System Status**: Enterprise-Grade | **Architecture**: Multi-Agent | **Deployment**: Production-Ready


---

## Testing

```powershell
# Run all tests
pytest

# Run specific test
pytest tests/test_entity_resolution.py

# Coverage report
pytest --cov=app tests/
```

---

## Monitoring

Access monitoring dashboards:
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3001 (admin/admin)

Metrics tracked:
- Query latency
- Graph database performance
- Agent execution times
- Cache hit rates
- Entity resolution accuracy

---


## Built for the Lyzr Ai Hiring Challenge Hackathon
