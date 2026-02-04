from fastapi import FastAPI, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text
from datetime import datetime

from .logging_config import get_logger
from .dependencies import get_db

# Import routers
from .routes import users, projects, tasks

# Initialize logger
logger = get_logger(__name__)


# Create FastAPI app
app = FastAPI(
    title="TaskHub API",
    description="A project and task management API",
    version="1.0.0"
)

# Configure CORS
# In production, replace ["*"] with your specific frontend domain(s)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this to your frontend URL in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global exception handlers
@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(_request, exc: SQLAlchemyError):
    """Handle database errors globally."""
    logger.error(f"Database error: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "A database error occurred. Please try again later."}
    )


@app.exception_handler(Exception)
async def general_exception_handler(_request, exc: Exception):
    """Handle unexpected errors globally."""
    logger.error(f"Unexpected error: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected error occurred. Please contact support."}
    )


# Include routers
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)


# ============================================================================
# ROOT & HEALTH ENDPOINTS
# ============================================================================

@app.get("/")
def root():
    """Welcome endpoint with API information."""
    return {
        "message": "Welcome to TaskHub API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "register": "POST /register",
            "login": "POST /login",
            "current_user": "GET /users/me",
            "user_projects": "GET /users/me/projects"
        }
    }


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    """
    Health check endpoint to verify API and database connectivity.

    Returns:
    - status: API running status
    - database: Database connection status
    - timestamp: Current server time
    """
    try:
        # Test database connection with a simple query
        db.execute(text("SELECT 1"))
        db_status = "connected"
        logger.info("Health check: Database connection successful")
    except Exception as e:
        db_status = "disconnected"
        logger.error(f"Health check: Database connection failed - {str(e)}")

    health_status = {
        "status": "healthy" if db_status == "connected" else "unhealthy",
        "database": db_status,
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0"
    }

    # Return 503 if database is down
    if db_status != "connected":
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=health_status
        )

    return health_status
