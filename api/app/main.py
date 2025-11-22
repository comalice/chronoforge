"""ChronoForge API main application."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import benchmarks, health, jobs, repos, search, mcp
from app.services.database import init_db, close_db
from app.services.qdrant import init_qdrant, close_qdrant
from app.services.temporal import init_temporal, close_temporal
from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler for startup/shutdown."""
    # Startup
    await init_db()
    await init_qdrant()
    await init_temporal()
    yield
    # Shutdown
    await close_temporal()
    await close_qdrant()
    await close_db()


app = FastAPI(
    title="ChronoForge API",
    description="Time-travel-capable knowledge lake for AI coding agents",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, tags=["Health"])
app.include_router(repos.router, prefix="/repos", tags=["Repositories"])
app.include_router(benchmarks.router, prefix="/benchmarks", tags=["Benchmarks"])
app.include_router(search.router, prefix="/search", tags=["Search"])
app.include_router(jobs.router, prefix="/jobs", tags=["Jobs"])
app.include_router(mcp.router, prefix="/mcp", tags=["MCP"])
