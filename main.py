"""
FastAPI application for serving FinanceMarker authentication tokens.
"""

import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

import aiofiles
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from config import settings
from scheduler import start_scheduler, shutdown_scheduler

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


class AuthData(BaseModel):
    """Model for authentication data response."""
    token: str
    cookies: str
    updated_at: str
    expires_at: str | None = None


class HealthResponse(BaseModel):
    """Model for health check response."""
    status: str
    timestamp: str
    db_exists: bool
    db_has_data: bool


class RefreshResponse(BaseModel):
    """Model for refresh endpoint response."""
    status: str
    message: str
    timestamp: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for FastAPI application.
    Starts and stops the scheduler.
    """
    logger.info("Starting DeepBriefParser application...")
    
    # Start the scheduler
    await start_scheduler()
    logger.info("Scheduler started successfully")
    
    yield
    
    # Shutdown the scheduler
    logger.info("Shutting down DeepBriefParser application...")
    await shutdown_scheduler()
    logger.info("Scheduler stopped successfully")


# Initialize FastAPI app
app = FastAPI(
    title="DeepBriefParser",
    description="Secure API for retrieving FinanceMarker authentication tokens",
    version="0.1.0",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def read_db_safe() -> Dict[str, Any]:
    """
    Safely read the database file with proper error handling.
    
    Returns:
        Dictionary containing auth data
        
    Raises:
        HTTPException: If file doesn't exist or contains invalid data
    """
    db_path = Path(settings.db_file_path)
    
    if not db_path.exists():
        logger.error(f"Database file not found: {db_path}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Database file not found. Please run parsing first."
        )
    
    try:
        async with aiofiles.open(db_path, mode='r', encoding='utf-8') as f:
            content = await f.read()
            
        if not content.strip():
            logger.error("Database file is empty")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Database is empty. Please run parsing first."
            )
            
        data = json.loads(content)
        
        # Validate required fields
        required_fields = ["token", "cookies"]
        missing_fields = [field for field in required_fields if field not in data]
        
        if missing_fields:
            logger.error(f"Missing required fields in database: {missing_fields}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Invalid database structure. Missing fields: {missing_fields}"
            )
        
        return data
        
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in database file: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database file contains invalid JSON"
        )
    except Exception as e:
        logger.error(f"Error reading database: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error reading database: {str(e)}"
        )


@app.get("/", include_in_schema=False)
async def root():
    """Root endpoint redirect to docs."""
    return JSONResponse(
        content={
            "message": "DeepBriefParser API",
            "docs": "/docs",
            "health": "/health",
        }
    )


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """
    Health check endpoint to verify service status.
    
    Returns:
        Health status including database state
    """
    db_path = Path(settings.db_file_path)
    db_exists = db_path.exists()
    db_has_data = False
    
    if db_exists:
        try:
            async with aiofiles.open(db_path, mode='r', encoding='utf-8') as f:
                content = await f.read()
            data = json.loads(content) if content.strip() else {}
            db_has_data = bool(data.get("token") and data.get("cookies"))
        except Exception as e:
            logger.warning(f"Error checking database in health check: {e}")
    
    logger.info("Health check requested")
    
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow().isoformat() + "Z",
        db_exists=db_exists,
        db_has_data=db_has_data,
    )


@app.get("/auth", response_model=AuthData, tags=["Authentication"])
async def get_auth_data():
    """
    Get current authentication token and cookies from database.
    
    Returns:
        Authentication data including token and cookies
        
    Raises:
        HTTPException: If database is not found or contains invalid data
    """
    logger.info("Auth data requested")
    
    try:
        data = await read_db_safe()
        logger.info("Auth data retrieved successfully")
        
        return AuthData(
            token=data["token"],
            cookies=data["cookies"],
            updated_at=data.get("updated_at", "unknown"),
            expires_at=data.get("expires_at"),
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in get_auth_data: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@app.post("/refresh", response_model=RefreshResponse, tags=["Authentication"])
async def refresh_auth():
    """
    Manually trigger parsing to refresh authentication data.
    Useful for testing or manual updates.
    
    Returns:
        Status of the refresh operation
    """
    logger.info("Manual refresh requested")
    
    try:
        # Import here to avoid circular imports
        from parser import FinanceMarkerParser
        
        parser = FinanceMarkerParser()
        await parser.parse()
        
        logger.info("Manual refresh completed successfully")
        
        return RefreshResponse(
            status="success",
            message="Authentication data refreshed successfully",
            timestamp=datetime.utcnow().isoformat() + "Z",
        )
        
    except Exception as e:
        logger.error(f"Error during manual refresh: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to refresh authentication data: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
        log_level=settings.log_level.lower(),
    )
