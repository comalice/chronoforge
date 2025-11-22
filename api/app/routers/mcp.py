"""MCP (Model Context Protocol) endpoints for dev assistant mode."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.database import get_db
from app.db.models import RepoModel
from app.mcp_tools import get_tool_definitions, execute_tool, MCPError
from app.mcp_tools.base import RepoContext

router = APIRouter()


async def get_repo_context(
    x_repo_id: str = Header(None, alias="X-Repo-ID"),
    repo_id: str = None,  # Alternative: query param
    db: AsyncSession = Depends(get_db),
) -> RepoContext:
    """
    Get repository context from X-Repo-ID header or repo_id param.

    The repo can be specified by:
    - UUID (e.g., "123e4567-e89b-12d3-a456-426614174000")
    - owner/name (e.g., "facebook/react")
    - name only (e.g., "react") - matches first repo with that name
    """
    repo_identifier = x_repo_id or repo_id
    if not repo_identifier:
        raise HTTPException(
            status_code=400,
            detail="Missing X-Repo-ID header or repo_id parameter",
        )

    # Try to find the repo
    repo = None

    # Try as UUID
    try:
        uuid = UUID(repo_identifier)
        result = await db.execute(select(RepoModel).where(RepoModel.id == uuid))
        repo = result.scalar_one_or_none()
    except ValueError:
        pass

    # Try as owner/name
    if not repo and "/" in repo_identifier:
        owner, name = repo_identifier.split("/", 1)
        result = await db.execute(
            select(RepoModel).where(
                (RepoModel.owner == owner) & (RepoModel.name == name)
            )
        )
        repo = result.scalar_one_or_none()

    # Try as name only
    if not repo:
        result = await db.execute(
            select(RepoModel).where(RepoModel.name == repo_identifier)
        )
        repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(
            status_code=404,
            detail=f"Repository not found: {repo_identifier}",
        )

    if repo.status != "ready":
        raise HTTPException(
            status_code=503,
            detail=f"Repository not ready (status: {repo.status}). Wait for indexing to complete.",
        )

    if not repo.git_path:
        raise HTTPException(
            status_code=503,
            detail="Repository git path not set. Re-index the repository.",
        )

    return RepoContext(
        repo_id=str(repo.id),
        owner=repo.owner,
        name=repo.name,
        commit=repo.last_ingested_commit or "HEAD",
        git_path=repo.git_path,
    )


@router.get("/tools")
async def list_tools():
    """List available MCP tools with their schemas."""
    return {
        "tools": get_tool_definitions(),
    }


@router.post("/tools/{tool_name}")
async def call_tool(
    tool_name: str,
    params: dict = {},
    ctx: RepoContext = Depends(get_repo_context),
    db: AsyncSession = Depends(get_db),
):
    """Execute an MCP tool."""
    try:
        result = await execute_tool(tool_name, params, ctx, db)
        return {
            "success": True,
            "result": result,
        }
    except MCPError as e:
        return {
            "success": False,
            "error": {
                "code": e.code,
                "message": e.message,
                "details": e.details,
            },
        }
    except Exception as e:
        return {
            "success": False,
            "error": {
                "code": -1,
                "message": str(e),
            },
        }


@router.get("/context")
async def get_context(
    ctx: RepoContext = Depends(get_repo_context),
):
    """Get current repository context (useful for debugging)."""
    return {
        "repo_id": ctx.repo_id,
        "owner": ctx.owner,
        "name": ctx.name,
        "commit": ctx.commit,
        "git_path": ctx.git_path,
    }
