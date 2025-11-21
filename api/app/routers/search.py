"""Search endpoints - the core "time machine" functionality."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.search import (
    SearchRequest,
    SearchResponse,
    SearchResult,
    CodeSearchRequest,
    CodeSearchResponse,
)
from app.services.database import get_db
from app.services.qdrant import get_qdrant, search_with_cutoff, get_collection_name
from app.services.embeddings import get_query_embedding
from app.routers.repos import RepoModel

router = APIRouter()


@router.post("", response_model=SearchResponse)
async def search(
    request: SearchRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Search the knowledge lake with optional time-travel cutoff.

    This is the core "time machine" search endpoint. When a cutoff is provided,
    only information that existed before that timestamp will be returned.
    """
    # Get repo info if filtering by repo
    collection_name = None
    if request.repo_id:
        result = await db.execute(
            select(RepoModel).where(RepoModel.id == request.repo_id)
        )
        repo = result.scalar_one_or_none()

        if not repo:
            raise HTTPException(status_code=404, detail="Repository not found")

        collection_name = get_collection_name(repo.owner, repo.name)
    else:
        # For now, require repo_id. Later we could search across all repos.
        raise HTTPException(
            status_code=400,
            detail="repo_id is required for search",
        )

    # Get query embedding
    try:
        query_vector = await get_query_embedding(request.query)
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Embedding service unavailable: {e}",
        )

    # Search with cutoff
    try:
        raw_results = await search_with_cutoff(
            collection_name=collection_name,
            query_vector=query_vector,
            cutoff=request.cutoff,
            source_types=request.source_types,
            limit=request.limit,
        )
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Vector search failed: {e}",
        )

    # Transform results
    results = [
        SearchResult(
            id=r["id"],
            score=r["score"],
            chunk_hash=r.get("chunk_hash", ""),
            source_type=r.get("source_type", "unknown"),
            source_id=r.get("source_id", ""),
            occurred_at=r.get("occurred_at"),
            content=r.get("content"),
            summary=r.get("summary"),
            repo_id=r.get("repo_id"),
            payload=r,
        )
        for r in raw_results
    ]

    return SearchResponse(
        results=results,
        query=request.query,
        cutoff=request.cutoff,
        total=len(results),
    )


@router.get("/{owner}/{name}/search")
async def search_repo(
    owner: str,
    name: str,
    q: str,
    cutoff: str | None = None,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """
    Convenience endpoint for searching a specific repository.

    Example: GET /search/langchain-ai/langchain/search?q=memory&cutoff=2023-07-12T00:00:00Z
    """
    # Find repo
    result = await db.execute(
        select(RepoModel).where(
            (RepoModel.owner == owner) & (RepoModel.name == name)
        )
    )
    repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(status_code=404, detail=f"Repository {owner}/{name} not found")

    # Parse cutoff if provided
    from datetime import datetime

    cutoff_dt = None
    if cutoff:
        try:
            cutoff_dt = datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid cutoff format. Use ISO 8601 (e.g., 2023-07-12T00:00:00Z)",
            )

    # Delegate to main search
    request = SearchRequest(
        query=q,
        repo_id=repo.id,
        cutoff=cutoff_dt,
        limit=limit,
    )

    return await search(request, db)


@router.post("/code", response_model=CodeSearchResponse)
async def search_code(
    request: CodeSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieve code at a specific commit (time machine for code).

    This uses git directly to get file contents at any historical commit.
    """
    # Find repo
    result = await db.execute(
        select(RepoModel).where(RepoModel.id == request.repo_id)
    )
    repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # TODO: Implement git show via LakeFS or local git bare repo
    # For now, return a placeholder
    raise HTTPException(
        status_code=501,
        detail="Code retrieval not yet implemented. Use git show directly.",
    )
