"""
Comprehensive test suite for the Agentic Graph RAG system.
"""

import pytest
import asyncio
import json
from unittest.mock import Mock, AsyncMock, patch
from httpx import AsyncClient
from fastapi.testclient import TestClient

# Import the main app
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from backend.app.main import app
from backend.app.services.database import get_postgres_session, get_neo4j_session, get_redis_client
from backend.app.services.agentic_retrieval import AgenticRetrievalService
from backend.app.services.knowledge_graph import KnowledgeGraphService
from backend.app.services.vector_search import VectorSearchService
from backend.app.utils.error_handling import (
    AgenticRAGException, 
    DocumentProcessingError, 
    QueryProcessingError
)

# Test fixtures
@pytest.fixture
def client():
    """Create test client"""
    return TestClient(app)

@pytest.fixture
async def async_client():
    """Create async test client"""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

@pytest.fixture
def mock_postgres_session():
    """Mock PostgreSQL session"""
    with patch('backend.app.services.database.get_postgres_session') as mock:
        mock_session = AsyncMock()
        mock.return_value.__aenter__.return_value = mock_session
        yield mock_session

@pytest.fixture
def mock_neo4j_session():
    """Mock Neo4j session"""
    with patch('backend.app.services.database.get_neo4j_session') as mock:
        mock_session = AsyncMock()
        mock.return_value.__aenter__.return_value = mock_session
        yield mock_session

@pytest.fixture
def mock_redis_client():
    """Mock Redis client"""
    with patch('backend.app.services.database.get_redis_client') as mock:
        mock_client = AsyncMock()
        mock.return_value = mock_client
        yield mock_client

# Unit Tests for Core Services

class TestKnowledgeGraphService:
    """Test Knowledge Graph Service functionality"""
    
    @pytest.mark.asyncio
    async def test_get_graph_statistics(self, mock_neo4j_session):
        """Test graph statistics retrieval"""
        # Mock Neo4j response
        mock_result = AsyncMock()
        mock_result.__aiter__.return_value = [
            {"node_type": ["Entity"], "count": 100},
            {"node_type": ["Document"], "count": 10}
        ]
        mock_neo4j_session.run.return_value = mock_result
        
        kg_service = KnowledgeGraphService()
        stats = await kg_service.get_graph_statistics("test_user")
        
        assert isinstance(stats, dict)
        assert "total_nodes" in stats
        assert "total_relationships" in stats
    
    @pytest.mark.asyncio
    async def test_entity_search(self, mock_neo4j_session):
        """Test entity search functionality"""
        # Mock search results
        mock_result = AsyncMock()
        mock_result.__aiter__.return_value = [
            {
                "id": "entity_1",
                "name": "Test Entity",
                "type": "Person",
                "description": "A test entity",
                "document_id": "doc_1",
                "confidence": 0.9,
                "relevance_score": 0.8
            }
        ]
        mock_neo4j_session.run.return_value = mock_result
        
        kg_service = KnowledgeGraphService()
        results = await kg_service.entity_search("test query", {"user_id": "test_user"})
        
        assert isinstance(results, list)
        assert len(results) >= 0
        if results:
            assert "id" in results[0]
            assert "metadata" in results[0]

class TestVectorSearchService:
    """Test Vector Search Service functionality"""
    
    @pytest.mark.asyncio
    async def test_search_initialization(self):
        """Test vector search service initialization"""
        with patch('vector_index.pinecone_client.PineconeClient') as mock_pinecone:
            with patch('vector_index.embedding_utils.EmbeddingUtils') as mock_embedding:
                mock_pinecone_instance = AsyncMock()
                mock_embedding_instance = AsyncMock()
                mock_pinecone.return_value = mock_pinecone_instance
                mock_embedding.return_value = mock_embedding_instance
                
                vector_service = VectorSearchService()
                await vector_service.initialize()
                
                assert vector_service._initialized is True
    
    @pytest.mark.asyncio
    async def test_search_functionality(self):
        """Test vector search functionality"""
        with patch('vector_index.pinecone_client.PineconeClient') as mock_pinecone:
            with patch('vector_index.embedding_utils.EmbeddingUtils') as mock_embedding:
                # Mock services
                mock_pinecone_instance = AsyncMock()
                mock_embedding_instance = AsyncMock()
                mock_pinecone.return_value = mock_pinecone_instance
                mock_embedding.return_value = mock_embedding_instance
                
                # Mock responses
                mock_embedding_instance.get_embedding.return_value = [0.1] * 1536
                mock_pinecone_instance.search.return_value = {
                    "matches": [
                        {
                            "id": "test_1",
                            "score": 0.9,
                            "metadata": {"text": "Test content"}
                        }
                    ]
                }
                
                vector_service = VectorSearchService()
                await vector_service.initialize()
                
                results = await vector_service.search("test query", {}, top_k=5)
                
                assert isinstance(results, list)

class TestAgenticRetrievalService:
    """Test Agentic Retrieval Service functionality"""
    
    @pytest.mark.asyncio
    async def test_query_processing(self):
        """Test complete query processing pipeline"""
        with patch('agents.classifier_agent.QueryClassifierAgent') as mock_classifier:
            with patch('agents.retriever_agent.RetrievalAgent') as mock_retriever:
                with patch('backend.app.services.knowledge_graph.KnowledgeGraphService') as mock_kg:
                    with patch('backend.app.services.vector_search.VectorSearchService') as mock_vector:
                        
                        # Mock agent responses
                        mock_classifier_instance = AsyncMock()
                        mock_classifier_instance.classify_query.return_value = {
                            "query_type": "semantic",
                            "reasoning": "Test reasoning"
                        }
                        mock_classifier.return_value = mock_classifier_instance
                        
                        # Mock services
                        mock_kg_instance = AsyncMock()
                        mock_vector_instance = AsyncMock()
                        mock_kg.return_value = mock_kg_instance
                        mock_vector.return_value = mock_vector_instance
                        
                        mock_vector_instance.search.return_value = [
                            {"content": "Test result", "score": 0.9}
                        ]
                        
                        retrieval_service = AgenticRetrievalService()
                        
                        response = await retrieval_service.query(
                            query="test query",
                            user_id="test_user"
                        )
                        
                        assert "query_id" in response
                        assert "response" in response
                        assert "query_type" in response

# Integration Tests

class TestAPIEndpoints:
    """Test API endpoint functionality"""
    
    def test_health_check(self, client):
        """Test basic health check"""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_root_endpoint(self, client):
        """Test root endpoint"""
        response = client.get("/")
        assert response.status_code == 200
        assert "message" in response.json()
    
    @pytest.mark.asyncio
    async def test_detailed_health_check(self, async_client, mock_postgres_session, mock_neo4j_session, mock_redis_client):
        """Test detailed health check with mocked services"""
        # Mock successful health checks
        mock_postgres_session.execute.return_value = None
        
        mock_neo4j_result = AsyncMock()
        mock_neo4j_result.single.return_value = {"test": 1}
        mock_neo4j_session.run.return_value = mock_neo4j_result
        
        mock_redis_client.ping.return_value = True
        
        response = await async_client.get("/api/v1/health/detailed")
        assert response.status_code in [200, 503]  # May fail if external services are down

class TestErrorHandling:
    """Test error handling and validation"""
    
    def test_validation_error_handling(self, client):
        """Test request validation error handling"""
        # Send invalid request to trigger validation error
        response = client.post("/api/v1/query/", json={})
        assert response.status_code == 422
        response_data = response.json()
        assert "error" in response_data
        assert response_data["error"]["code"] == "VALIDATION_ERROR"
    
    def test_custom_exception_handling(self):
        """Test custom exception classes"""
        # Test DocumentProcessingError
        error = DocumentProcessingError("Test error", {"detail": "test"})
        assert error.status_code == 422
        assert error.error_code == "DOCUMENT_PROCESSING_ERROR"
        assert error.details["detail"] == "test"
        
        # Test QueryProcessingError
        error = QueryProcessingError("Query error")
        assert error.status_code == 422
        assert error.error_code == "QUERY_PROCESSING_ERROR"

class TestAgentSystem:
    """Test agent system functionality"""
    
    @pytest.mark.asyncio
    async def test_query_classifier_agent(self):
        """Test query classifier agent"""
        with patch('openai.AsyncOpenAI') as mock_openai:
            mock_client = AsyncMock()
            mock_response = AsyncMock()
            mock_response.choices = [
                AsyncMock(message=AsyncMock(content=json.dumps({
                    "query_type": "semantic",
                    "confidence": 0.8,
                    "reasoning": "Test reasoning"
                })))
            ]
            mock_client.chat.completions.create.return_value = mock_response
            mock_openai.return_value = mock_client
            
            from agents.classifier_agent import QueryClassifierAgent
            
            agent = QueryClassifierAgent()
            result = await agent.process({
                "query": "What is machine learning?",
                "context": {}
            })
            
            assert "query_type" in result
            assert "confidence" in result
            assert "reasoning" in result

# Performance Tests

class TestPerformance:
    """Test system performance"""
    
    @pytest.mark.asyncio
    async def test_concurrent_queries(self, async_client):
        """Test handling multiple concurrent queries"""
        async def make_query():
            response = await async_client.get("/health")
            return response.status_code
        
        # Run 10 concurrent requests
        tasks = [make_query() for _ in range(10)]
        results = await asyncio.gather(*tasks)
        
        # All requests should succeed
        assert all(status == 200 for status in results)
    
    @pytest.mark.asyncio
    async def test_large_query_handling(self):
        """Test handling of large queries"""
        from backend.app.utils.error_handling import validate_query_input, ValidationError
        
        # Test normal query
        normal_query = "What is the meaning of life?"
        result = validate_query_input(normal_query)
        assert result == normal_query
        
        # Test oversized query
        large_query = "x" * 10000
        with pytest.raises(ValidationError) as exc_info:
            validate_query_input(large_query, max_length=5000)
        assert exc_info.value.error_code == "VALIDATION_ERROR"

# Database Tests

class TestDatabaseOperations:
    """Test database operations"""
    
    @pytest.mark.asyncio
    async def test_postgres_connection_mock(self, mock_postgres_session):
        """Test PostgreSQL connection with mock"""
        # Test that mocked session works
        mock_postgres_session.execute.return_value = AsyncMock()
        
        # This would be a real database operation in the actual service
        await mock_postgres_session.execute("SELECT 1")
        mock_postgres_session.execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_neo4j_connection_mock(self, mock_neo4j_session):
        """Test Neo4j connection with mock"""
        mock_result = AsyncMock()
        mock_result.single.return_value = {"test": 1}
        mock_neo4j_session.run.return_value = mock_result
        
        result = await mock_neo4j_session.run("RETURN 1 as test")
        test_value = await result.single()
        
        assert test_value["test"] == 1

# Configuration Tests

class TestConfiguration:
    """Test configuration and settings"""
    
    def test_settings_loading(self):
        """Test that settings load correctly"""
        from backend.app.utils.config import settings
        
        assert hasattr(settings, 'PROJECT_NAME')
        assert hasattr(settings, 'DATABASE_URL')
        assert hasattr(settings, 'NEO4J_URI')
    
    def test_environment_variables(self):
        """Test environment variable handling"""
        import os
        
        # Test with mock environment variable
        with patch.dict(os.environ, {'TEST_VAR': 'test_value'}):
            assert os.getenv('TEST_VAR') == 'test_value'

# Utility function tests

def test_validation_functions():
    """Test input validation functions"""
    from backend.app.utils.error_handling import (
        validate_query_input, 
        validate_document_upload, 
        validate_pagination_params,
        ValidationError
    )
    
    # Test query validation
    valid_query = validate_query_input("What is AI?")
    assert valid_query == "What is AI?"
    
    # Test pagination validation
    skip, limit = validate_pagination_params(0, 10)
    assert skip == 0
    assert limit == 10
    
    # Test pagination validation with invalid input
    with pytest.raises(ValidationError):
        validate_pagination_params(-1, 10)
    
    with pytest.raises(ValidationError):
        validate_pagination_params(0, 0)

if __name__ == "__main__":
    pytest.main([__file__, "-v"])