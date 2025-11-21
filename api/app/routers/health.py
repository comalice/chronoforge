"""Health check endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.database import get_db
from app.services.qdrant import get_qdrant
from app.services.temporal import get_temporal

router = APIRouter()


@router.get("/health")
async def health_check():
    """Basic health check."""
    return {"status": "healthy"}


@router.get("/health/ready")
async def readiness_check(db: AsyncSession = Depends(get_db)):
    """
    Readiness check - verifies all dependencies are available.
    """
    checks = {
        "database": False,
        "qdrant": False,
        "temporal": False,
    }

    # Check database
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception as e:
        checks["database_error"] = str(e)

    # Check Qdrant
    try:
        client = get_qdrant()
        client.get_collections()
        checks["qdrant"] = True
    except Exception as e:
        checks["qdrant_error"] = str(e)

    # Check Temporal
    try:
        client = get_temporal()
        # Simple check - if we got here, client is connected
        checks["temporal"] = True
    except Exception as e:
        checks["temporal_error"] = str(e)

    all_healthy = all(checks.get(k, False) for k in ["database", "qdrant", "temporal"])

    return {
        "status": "ready" if all_healthy else "degraded",
        "checks": checks,
    }
