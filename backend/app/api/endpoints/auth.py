from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
from typing import List, Optional, Dict, Any
import logging

from app.services.auth import get_current_user

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/login")
async def login(username: str, password: str):
    """Authenticate user and return access token"""
    try:
        from app.services.auth import authenticate_user, create_access_token
        
        user = authenticate_user(username, password)
        if not user:
            raise HTTPException(status_code=401, detail="Incorrect username or password")
        
        access_token = create_access_token(data={
            "sub": user["username"],
            "user_id": user["id"],
            "email": user["email"]
        })
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": {
                "id": user["id"],
                "username": user["username"], 
                "email": user["email"]
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during login: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/me")
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """Get current user information"""
    return {
        "id": current_user["id"],
        "username": current_user["username"],
        "email": current_user["email"]
    }

@router.post("/logout")
async def logout(current_user: dict = Depends(get_current_user)):
    """Logout current user (client should discard token)"""
    return {"message": "Successfully logged out"}