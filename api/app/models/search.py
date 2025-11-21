"""Search models."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class SearchRequest(BaseModel):
    """Request model for vector search."""

    query: str
    repo_id: UUID | None = None
    cutoff: datetime | None = None  # Time travel cutoff
    source_types: list[str] | None = None  # Filter by source type
    limit: int = 20


class SearchResult(BaseModel):
    """A single search result."""

    id: str
    score: float
    chunk_hash: str
    source_type: str
    source_id: str
    occurred_at: datetime
    content: str | None = None
    summary: str | None = None
    repo_id: UUID | None = None
    payload: dict | None = None


class SearchResponse(BaseModel):
    """Response model for search results."""

    results: list[SearchResult]
    query: str
    cutoff: datetime | None = None
    total: int


class CodeSearchRequest(BaseModel):
    """Request model for code search (time machine)."""

    repo_id: UUID
    path: str
    commit: str | None = None  # If None, uses HEAD


class CodeSearchResponse(BaseModel):
    """Response model for code search."""

    path: str
    commit: str
    content: str
    language: str | None = None
