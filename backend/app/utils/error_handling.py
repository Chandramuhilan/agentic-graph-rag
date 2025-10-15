"""
Comprehensive error handling and validation for the Agentic Graph RAG system.
"""

import logging
import traceback
from typing import Any, Dict, Optional
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import asyncio

logger = logging.getLogger(__name__)

class AgenticRAGException(Exception):
    """Base exception for Agentic RAG system"""
    
    def __init__(
        self,
        message: str,
        status_code: int = 500,
        error_code: str = "INTERNAL_ERROR",
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}
        super().__init__(self.message)

class DocumentProcessingError(AgenticRAGException):
    """Raised when document processing fails"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=422,
            error_code="DOCUMENT_PROCESSING_ERROR",
            details=details
        )

class VectorSearchError(AgenticRAGException):
    """Raised when vector search operations fail"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=503,
            error_code="VECTOR_SEARCH_ERROR",
            details=details
        )

class GraphSearchError(AgenticRAGException):
    """Raised when graph search operations fail"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=503,
            error_code="GRAPH_SEARCH_ERROR",
            details=details
        )

class QueryProcessingError(AgenticRAGException):
    """Raised when query processing fails"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=422,
            error_code="QUERY_PROCESSING_ERROR",
            details=details
        )

class AgentExecutionError(AgenticRAGException):
    """Raised when agent execution fails"""
    
    def __init__(self, message: str, agent_name: str, details: Optional[Dict[str, Any]] = None):
        enhanced_details = details or {}
        enhanced_details["agent_name"] = agent_name
        
        super().__init__(
            message=message,
            status_code=500,
            error_code="AGENT_EXECUTION_ERROR",
            details=enhanced_details
        )

class DatabaseConnectionError(AgenticRAGException):
    """Raised when database connection fails"""
    
    def __init__(self, message: str, database_type: str, details: Optional[Dict[str, Any]] = None):
        enhanced_details = details or {}
        enhanced_details["database_type"] = database_type
        
        super().__init__(
            message=message,
            status_code=503,
            error_code="DATABASE_CONNECTION_ERROR",
            details=enhanced_details
        )

class AuthenticationError(AgenticRAGException):
    """Raised when authentication fails"""
    
    def __init__(self, message: str = "Authentication failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=401,
            error_code="AUTHENTICATION_ERROR",
            details=details
        )

class AuthorizationError(AgenticRAGException):
    """Raised when authorization fails"""
    
    def __init__(self, message: str = "Access denied", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=403,
            error_code="AUTHORIZATION_ERROR",
            details=details
        )

class RateLimitError(AgenticRAGException):
    """Raised when rate limits are exceeded"""
    
    def __init__(self, message: str = "Rate limit exceeded", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            status_code=429,
            error_code="RATE_LIMIT_ERROR",
            details=details
        )

class ValidationError(AgenticRAGException):
    """Raised when input validation fails"""
    
    def __init__(self, message: str, field: Optional[str] = None, details: Optional[Dict[str, Any]] = None):
        enhanced_details = details or {}
        if field:
            enhanced_details["field"] = field
        
        super().__init__(
            message=message,
            status_code=400,
            error_code="VALIDATION_ERROR",
            details=enhanced_details
        )

# Error handlers for FastAPI
async def agentic_rag_exception_handler(request: Request, exc: AgenticRAGException):
    """Handle custom Agentic RAG exceptions"""
    
    logger.error(
        f"AgenticRAG Error: {exc.error_code} - {exc.message}",
        extra={
            "error_code": exc.error_code,
            "status_code": exc.status_code,
            "details": exc.details,
            "path": request.url.path,
            "method": request.method
        }
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
                "timestamp": "2024-01-01T00:00:00Z",  # Would use actual timestamp
                "path": request.url.path
            }
        }
    )

async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle standard HTTP exceptions"""
    
    logger.warning(
        f"HTTP Error: {exc.status_code} - {exc.detail}",
        extra={
            "status_code": exc.status_code,
            "path": request.url.path,
            "method": request.method
        }
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": "HTTP_ERROR",
                "message": exc.detail,
                "details": {},
                "timestamp": "2024-01-01T00:00:00Z",
                "path": request.url.path
            }
        }
    )

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle request validation errors"""
    
    # Extract validation error details
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(x) for x in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })
    
    logger.warning(
        f"Validation Error: {len(errors)} validation issues",
        extra={
            "errors": errors,
            "path": request.url.path,
            "method": request.method
        }
    )
    
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": {
                    "validation_errors": errors
                },
                "timestamp": "2024-01-01T00:00:00Z",
                "path": request.url.path
            }
        }
    )

async def general_exception_handler(request: Request, exc: Exception):
    """Handle all other exceptions"""
    
    # Log full traceback for debugging
    logger.error(
        f"Unhandled Exception: {type(exc).__name__} - {str(exc)}",
        extra={
            "exception_type": type(exc).__name__,
            "path": request.url.path,
            "method": request.method,
            "traceback": traceback.format_exc()
        }
    )
    
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred",
                "details": {
                    "exception_type": type(exc).__name__
                },
                "timestamp": "2024-01-01T00:00:00Z",
                "path": request.url.path
            }
        }
    )

# Utility functions for error handling
def handle_database_error(operation: str, database_type: str, error: Exception):
    """Convert database errors to appropriate custom exceptions"""
    
    error_message = str(error)
    
    if "connection" in error_message.lower():
        raise DatabaseConnectionError(
            f"Failed to connect to {database_type}",
            database_type=database_type,
            details={"operation": operation, "original_error": error_message}
        )
    elif "timeout" in error_message.lower():
        raise DatabaseConnectionError(
            f"{database_type} operation timed out",
            database_type=database_type,
            details={"operation": operation, "original_error": error_message}
        )
    else:
        raise AgenticRAGException(
            f"Database operation failed: {operation}",
            status_code=500,
            error_code="DATABASE_ERROR",
            details={"database_type": database_type, "operation": operation, "original_error": error_message}
        )

def handle_llm_error(operation: str, error: Exception):
    """Convert LLM errors to appropriate custom exceptions"""
    
    error_message = str(error)
    
    if "rate limit" in error_message.lower():
        raise RateLimitError(
            "LLM rate limit exceeded",
            details={"operation": operation, "original_error": error_message}
        )
    elif "api key" in error_message.lower():
        raise AuthenticationError(
            "Invalid or missing LLM API key",
            details={"operation": operation, "original_error": error_message}
        )
    elif "quota" in error_message.lower():
        raise RateLimitError(
            "LLM quota exceeded",
            details={"operation": operation, "original_error": error_message}
        )
    else:
        raise AgenticRAGException(
            f"LLM operation failed: {operation}",
            status_code=502,
            error_code="LLM_ERROR",
            details={"operation": operation, "original_error": error_message}
        )

def handle_vector_search_error(operation: str, error: Exception):
    """Convert vector search errors to appropriate custom exceptions"""
    
    error_message = str(error)
    
    if "api key" in error_message.lower():
        raise AuthenticationError(
            "Invalid or missing Pinecone API key",
            details={"operation": operation, "original_error": error_message}
        )
    elif "quota" in error_message.lower():
        raise RateLimitError(
            "Pinecone quota exceeded",
            details={"operation": operation, "original_error": error_message}
        )
    elif "index" in error_message.lower() and "not found" in error_message.lower():
        raise VectorSearchError(
            "Vector index not found",
            details={"operation": operation, "original_error": error_message}
        )
    else:
        raise VectorSearchError(
            f"Vector search operation failed: {operation}",
            details={"operation": operation, "original_error": error_message}
        )

# Input validation utilities
def validate_query_input(query: str, max_length: int = 5000) -> str:
    """Validate and sanitize query input"""
    
    if not query or not query.strip():
        raise ValidationError("Query cannot be empty", field="query")
    
    query = query.strip()
    
    if len(query) > max_length:
        raise ValidationError(
            f"Query too long (max {max_length} characters)",
            field="query",
            details={"current_length": len(query), "max_length": max_length}
        )
    
    # Basic sanitization
    if any(char in query for char in ['<', '>', '"', "'"]):
        logger.warning(f"Query contains potentially unsafe characters: {query[:100]}...")
    
    return query

def validate_document_upload(filename: str, content_type: str, size: int) -> None:
    """Validate document upload parameters"""
    
    # Validate filename
    if not filename or not filename.strip():
        raise ValidationError("Filename cannot be empty", field="filename")
    
    # Validate file extension
    allowed_extensions = ['.pdf', '.docx', '.txt', '.csv', '.md']
    file_extension = '.' + filename.split('.')[-1].lower() if '.' in filename else ''
    
    if file_extension not in allowed_extensions:
        raise ValidationError(
            f"Unsupported file type: {file_extension}",
            field="filename",
            details={"allowed_extensions": allowed_extensions}
        )
    
    # Validate content type
    allowed_content_types = [
        'application/pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'text/plain',
        'text/csv',
        'text/markdown'
    ]
    
    if content_type not in allowed_content_types:
        raise ValidationError(
            f"Unsupported content type: {content_type}",
            field="content_type",
            details={"allowed_content_types": allowed_content_types}
        )
    
    # Validate file size (100MB limit)
    max_size = 100 * 1024 * 1024
    if size > max_size:
        raise ValidationError(
            f"File too large (max {max_size} bytes)",
            field="size",
            details={"current_size": size, "max_size": max_size}
        )

def validate_pagination_params(skip: int, limit: int) -> tuple[int, int]:
    """Validate pagination parameters"""
    
    if skip < 0:
        raise ValidationError("Skip parameter cannot be negative", field="skip")
    
    if limit <= 0:
        raise ValidationError("Limit parameter must be positive", field="limit")
    
    if limit > 1000:
        raise ValidationError("Limit parameter too large (max 1000)", field="limit")
    
    return skip, limit

# Retry decorator with exponential backoff
def retry_with_backoff(max_retries: int = 3, base_delay: float = 1.0):
    """Decorator for retrying operations with exponential backoff"""
    
    def decorator(func):
        async def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    
                    if attempt == max_retries:
                        break
                    
                    # Exponential backoff
                    delay = base_delay * (2 ** attempt)
                    logger.warning(
                        f"Attempt {attempt + 1} failed, retrying in {delay}s: {str(e)}"
                    )
                    await asyncio.sleep(delay)
            
            # Re-raise the last exception
            raise last_exception
        
        return wrapper
    return decorator

# Circuit breaker for external services
class CircuitBreaker:
    """Simple circuit breaker pattern implementation"""
    
    def __init__(self, failure_threshold: int = 5, timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    
    async def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection"""
        
        if self.state == "OPEN":
            if self._should_attempt_reset():
                self.state = "HALF_OPEN"
            else:
                raise AgenticRAGException(
                    "Service temporarily unavailable (circuit breaker open)",
                    status_code=503,
                    error_code="SERVICE_UNAVAILABLE"
                )
        
        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result
            
        except Exception as e:
            self._on_failure()
            raise
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset"""
        if self.last_failure_time is None:
            return True
        
        import time
        return time.time() - self.last_failure_time >= self.timeout
    
    def _on_success(self):
        """Handle successful call"""
        self.failure_count = 0
        self.state = "CLOSED"
    
    def _on_failure(self):
        """Handle failed call"""
        import time
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"