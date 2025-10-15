from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import List, Optional, Dict, Any
import logging

from app.services.auth import get_current_user
from app.services.ontology_manager import OntologyManager
from app.models.ontology import OntologyCreate, OntologyResponse, OntologyUpdate

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/", response_model=OntologyResponse)
async def create_ontology(
    ontology_data: OntologyCreate,
    current_user: dict = Depends(get_current_user)
):
    """Create a new ontology schema"""
    try:
        ontology_manager = OntologyManager()
        
        ontology = await ontology_manager.create_ontology(
            name=ontology_data.name,
            description=ontology_data.description,
            user_id=current_user["id"],
            entity_types=ontology_data.entity_types,
            relation_types=ontology_data.relation_types,
            attributes=ontology_data.attributes
        )
        
        return ontology
        
    except Exception as e:
        logger.error(f"Error creating ontology: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error creating ontology: {str(e)}")

@router.get("/", response_model=List[OntologyResponse])
async def list_ontologies(
    skip: int = 0,
    limit: int = 100,
    current_user: dict = Depends(get_current_user)
):
    """List user's ontologies"""
    try:
        ontology_manager = OntologyManager()
        
        ontologies = await ontology_manager.list_user_ontologies(
            user_id=current_user["id"],
            skip=skip,
            limit=limit
        )
        
        return ontologies
        
    except Exception as e:
        logger.error(f"Error listing ontologies: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error listing ontologies: {str(e)}")

@router.get("/{ontology_id}", response_model=OntologyResponse)
async def get_ontology(
    ontology_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get specific ontology details"""
    try:
        ontology_manager = OntologyManager()
        
        ontology = await ontology_manager.get_ontology(ontology_id)
        
        if not ontology:
            raise HTTPException(status_code=404, detail="Ontology not found")
        
        # Check permissions
        if ontology.user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        return ontology
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting ontology: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting ontology: {str(e)}")

@router.put("/{ontology_id}", response_model=OntologyResponse)
async def update_ontology(
    ontology_id: str,
    ontology_update: OntologyUpdate,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user)
):
    """Update ontology and optionally reprocess associated documents"""
    try:
        ontology_manager = OntologyManager()
        
        # Check permissions
        ontology = await ontology_manager.get_ontology(ontology_id)
        if not ontology:
            raise HTTPException(status_code=404, detail="Ontology not found")
        
        if ontology.user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Update ontology
        updated_ontology = await ontology_manager.update_ontology(
            ontology_id=ontology_id,
            updates=ontology_update.dict(exclude_unset=True)
        )
        
        # Schedule document reprocessing if requested
        if ontology_update.reprocess_documents:
            from app.utils.background_tasks import update_ontology_task
            background_tasks.add_task(update_ontology_task, ontology_id, ontology_update.dict())
        
        return updated_ontology
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating ontology: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error updating ontology: {str(e)}")

@router.delete("/{ontology_id}")
async def delete_ontology(
    ontology_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Delete ontology and associated data"""
    try:
        ontology_manager = OntologyManager()
        
        # Check permissions
        ontology = await ontology_manager.get_ontology(ontology_id)
        if not ontology:
            raise HTTPException(status_code=404, detail="Ontology not found")
        
        if ontology.user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Delete ontology
        await ontology_manager.delete_ontology(ontology_id)
        
        return {"message": "Ontology deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting ontology: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error deleting ontology: {str(e)}")

@router.post("/{ontology_id}/suggest")
async def suggest_ontology_improvements(
    ontology_id: str,
    sample_text: str,
    current_user: dict = Depends(get_current_user)
):
    """Get LLM-powered suggestions for ontology improvements"""
    try:
        ontology_manager = OntologyManager()
        
        # Check permissions
        ontology = await ontology_manager.get_ontology(ontology_id)
        if not ontology:
            raise HTTPException(status_code=404, detail="Ontology not found")
        
        if ontology.user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Generate suggestions
        suggestions = await ontology_manager.suggest_improvements(
            ontology_id=ontology_id,
            sample_text=sample_text
        )
        
        return {"suggestions": suggestions}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating ontology suggestions: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating suggestions: {str(e)}")

@router.post("/{ontology_id}/validate")
async def validate_ontology(
    ontology_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Validate ontology structure and relationships"""
    try:
        ontology_manager = OntologyManager()
        
        # Check permissions
        ontology = await ontology_manager.get_ontology(ontology_id)
        if not ontology:
            raise HTTPException(status_code=404, detail="Ontology not found")
        
        if ontology.user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Validate ontology
        validation_result = await ontology_manager.validate_ontology(ontology_id)
        
        return validation_result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error validating ontology: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error validating ontology: {str(e)}")

@router.get("/{ontology_id}/export")
async def export_ontology(
    ontology_id: str,
    format: str = "json",  # json, owl, rdf
    current_user: dict = Depends(get_current_user)
):
    """Export ontology in various formats"""
    try:
        if format not in ["json", "owl", "rdf"]:
            raise HTTPException(status_code=400, detail="Unsupported export format")
        
        ontology_manager = OntologyManager()
        
        # Check permissions
        ontology = await ontology_manager.get_ontology(ontology_id)
        if not ontology:
            raise HTTPException(status_code=404, detail="Ontology not found")
        
        if ontology.user_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Export ontology
        exported_data = await ontology_manager.export_ontology(ontology_id, format)
        
        return JSONResponse(content=exported_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting ontology: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error exporting ontology: {str(e)}")

@router.post("/import")
async def import_ontology(
    ontology_data: dict,
    format: str = "json",
    current_user: dict = Depends(get_current_user)
):
    """Import ontology from external format"""
    try:
        if format not in ["json", "owl", "rdf"]:
            raise HTTPException(status_code=400, detail="Unsupported import format")
        
        ontology_manager = OntologyManager()
        
        # Import ontology
        imported_ontology = await ontology_manager.import_ontology(
            ontology_data=ontology_data,
            format=format,
            user_id=current_user["id"]
        )
        
        return imported_ontology
        
    except Exception as e:
        logger.error(f"Error importing ontology: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error importing ontology: {str(e)}")