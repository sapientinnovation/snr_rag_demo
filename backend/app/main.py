
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.health import router as health_router
from app.api.chat import router as chat_router
from app.api.conversations import router as conversations_router
from app.db.database import Base, engine
from app.db import models


# Create database tables automatically
Base.metadata.create_all(bind=engine)


app = FastAPI(
    title=settings.APP_NAME,
    description="Sapient AI Agent - Intelligent AI-powered application",
    version="1.0.0",
    debug=settings.DEBUG
)


# Configure CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to SAPIENT AI Agent",
        "status": "running",
        "environment": settings.APP_ENV
    }


# Register API routers
app.include_router(health_router)
app.include_router(chat_router)
app.include_router(conversations_router)
