
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.db.database import engine

router = APIRouter()


@router.get("/health")
async def health():
    return {
        "status": "healthy",
        "application": "SAPIENT AI Agent",
    }


@router.get("/ready")
async def readiness():

    checks = {
        "database": "unavailable",
    }

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        checks["database"] = "connected"

    except Exception:
        pass

    is_ready = checks["database"] == "connected"

    return JSONResponse(
        status_code=200 if is_ready else 503,
        content={
            "status": "ready" if is_ready else "not_ready",
            "services": checks,
        },
    )
