from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse, StreamingResponse
from typing import List, Optional, Dict, Any, AsyncGenerator
import json
import logging

from app.services.auth import get_current_user
from app.services.agentic_retrieval import AgenticRetrievalService
from app.models.query import QueryRequest, QueryResponse, QueryType

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/", response_model=QueryResponse)
async def query_knowledge_graph(
    query_request: QueryRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Query the knowledge graph using agentic retrieval.
    
    The system uses multiple agents to:
    1. Classify the query type (semantic, relational, hybrid)
    2. Plan the retrieval strategy
    3. Execute retrieval across vector and graph databases
    4. Rerank and fuse results
    5. Generate response with provenance
    """
    try:
        retrieval_service = AgenticRetrievalService()
        
        # Execute agentic retrieval
        response = await retrieval_service.query(
            query=query_request.query,
            user_id=current_user["id"],
            ontology_id=query_request.ontology_id,
            document_ids=query_request.document_ids,
            query_type=query_request.query_type,
            max_results=query_request.max_results,
            include_provenance=query_request.include_provenance
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Error processing query: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing query: {str(e)}")

@router.post("/stream")
async def stream_query_response(
    query_request: QueryRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Stream query response for real-time feedback.
    
    Returns Server-Sent Events (SSE) with:
    - Query classification
    - Retrieval progress
    - Streaming LLM response
    - Final provenance data
    """
    
    async def generate_stream() -> AsyncGenerator[str, None]:
        try:
            retrieval_service = AgenticRetrievalService()
            
            # Stream the query processing
            async for chunk in retrieval_service.stream_query(
                query=query_request.query,
                user_id=current_user["id"],
                ontology_id=query_request.ontology_id,
                document_ids=query_request.document_ids,
                query_type=query_request.query_type,
                max_results=query_request.max_results,
                include_provenance=query_request.include_provenance
            ):
                yield f"data: {json.dumps(chunk)}\n\n"
            
            # Send completion signal
            yield f"data: {json.dumps({'type': 'complete'})}\n\n"
            
        except Exception as e:
            logger.error(f"Error in stream query: {str(e)}")
            error_data = {
                "type": "error",
                "error": str(e)
            }
            yield f"data: {json.dumps(error_data)}\n\n"
    
    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )

@router.get("/history")
async def get_query_history(
    skip: int = 0,
    limit: int = 50,
    current_user: dict = Depends(get_current_user)
):
    """Get user's query history"""
    try:
        retrieval_service = AgenticRetrievalService()
        
        history = await retrieval_service.get_query_history(
            user_id=current_user["id"],
            skip=skip,
            limit=limit
        )
        
        return {"queries": history}
        
    except Exception as e:
        logger.error(f"Error getting query history: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting query history: {str(e)}")

@router.get("/suggestions")
async def get_query_suggestions(
    query_prefix: str,
    ontology_id: Optional[str] = None,
    document_ids: Optional[List[str]] = None,
    current_user: dict = Depends(get_current_user)
):
    """Get query suggestions based on knowledge graph content"""
    try:
        retrieval_service = AgenticRetrievalService()
        
        suggestions = await retrieval_service.get_query_suggestions(
            query_prefix=query_prefix,
            user_id=current_user["id"],
            ontology_id=ontology_id,
            document_ids=document_ids
        )
        
        return {"suggestions": suggestions}
        
    except Exception as e:
        logger.error(f"Error getting query suggestions: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting query suggestions: {str(e)}")

@router.post("/feedback")
async def provide_query_feedback(
    query_id: str,
    rating: int,
    feedback: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """Provide feedback on query results for system improvement"""
    try:
        if rating < 1 or rating > 5:
            raise HTTPException(status_code=400, detail="Rating must be between 1 and 5")
        
        retrieval_service = AgenticRetrievalService()
        
        await retrieval_service.record_query_feedback(
            query_id=query_id,
            user_id=current_user["id"],
            rating=rating,
            feedback=feedback
        )
        
        return {"message": "Feedback recorded successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error recording feedback: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error recording feedback: {str(e)}")

@router.get("/analytics")
async def get_query_analytics(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """Get query analytics and usage statistics"""
    try:
        retrieval_service = AgenticRetrievalService()
        
        analytics = await retrieval_service.get_query_analytics(
            user_id=current_user["id"],
            start_date=start_date,
            end_date=end_date
        )
        
        return analytics
        
    except Exception as e:
        logger.error(f"Error getting analytics: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting analytics: {str(e)}")