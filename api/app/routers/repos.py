"""Repository endpoints."""

import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.repos import RepoCreate, RepoResponse, RepoListResponse
from app.services.database import get_db
from app.services.temporal import start_onboard_repo_workflow

router = APIRouter()


def parse_github_url(url: str) -> tuple[str, str]:
    """Extract owner and repo name from GitHub URL."""
    # Handle various GitHub URL formats
    patterns = [
        r"github\.com[:/]([^/]+)/([^/\.]+)",  # https or ssh
        r"github\.com/([^/]+)/([^/]+?)(?:\.git)?$",
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1), match.group(2).replace(".git", "")

    raise ValueError(f"Could not parse GitHub URL: {url}")


@router.post("", response_model=RepoResponse, status_code=status.HTTP_201_CREATED)
async def create_repo(
    repo: RepoCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Add a new repository and start the onboarding workflow.
    """
    url_str = str(repo.url)

    try:
        owner, name = parse_github_url(url_str)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Check if repo already exists
    result = await db.execute(
        select(func.count()).where(
            (RepoModel.owner == owner) & (RepoModel.name == name)
        )
    )
    if result.scalar() > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Repository {owner}/{name} already exists",
        )

    # Create repo record
    repo_record = RepoModel(
        url=url_str,
        owner=owner,
        name=name,
        default_branch="main",  # Will be updated during onboarding
        lakefs_repo_name=f"{owner}-{name}".lower(),
    )
    db.add(repo_record)
    await db.flush()

    # Start onboarding workflow
    try:
        workflow_id = await start_onboard_repo_workflow(repo_record.id, url_str)
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Failed to start onboarding workflow: {e}",
        )

    await db.commit()
    await db.refresh(repo_record)

    return repo_record


@router.get("", response_model=RepoListResponse)
async def list_repos(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """List all repositories."""
    offset = (page - 1) * page_size

    # Get total count
    count_result = await db.execute(select(func.count(RepoModel.id)))
    total = count_result.scalar()

    # Get repos
    result = await db.execute(
        select(RepoModel)
        .order_by(RepoModel.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    repos = result.scalars().all()

    return RepoListResponse(
        repos=repos,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{repo_id}", response_model=RepoResponse)
async def get_repo(
    repo_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a specific repository."""
    result = await db.execute(select(RepoModel).where(RepoModel.id == repo_id))
    repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    return repo


@router.delete("/{repo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_repo(
    repo_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Delete a repository and all associated data."""
    result = await db.execute(select(RepoModel).where(RepoModel.id == repo_id))
    repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    await db.delete(repo)
    await db.commit()


# SQLAlchemy model (inline for now, should be moved to db/models.py)
from sqlalchemy import Column, String, DateTime
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.sql import func as sql_func
import uuid

from app.services.database import Base


class RepoModel(Base):
    """SQLAlchemy model for repos table."""

    __tablename__ = "repos"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    url = Column(String, nullable=False, unique=True)
    owner = Column(String, nullable=False)
    name = Column(String, nullable=False)
    default_branch = Column(String, nullable=False, default="main")
    last_ingested_commit = Column(String, nullable=True)
    lakefs_repo_name = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=sql_func.now())
    updated_at = Column(DateTime(timezone=True), server_default=sql_func.now(), onupdate=sql_func.now())
