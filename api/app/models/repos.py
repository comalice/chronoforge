"""Repository models."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, HttpUrl, field_validator


class RepoCreate(BaseModel):
    """Request model for creating a new repository."""

    url: HttpUrl

    @field_validator("url")
    @classmethod
    def validate_github_url(cls, v: HttpUrl) -> HttpUrl:
        """Ensure URL is a valid GitHub repository URL."""
        url_str = str(v)
        if "github.com" not in url_str:
            raise ValueError("Only GitHub repositories are supported")
        return v


class RepoBase(BaseModel):
    """Base repository model."""

    id: UUID
    url: str
    owner: str
    name: str
    default_branch: str
    last_ingested_commit: str | None = None
    lakefs_repo_name: str | None = None
    git_path: str | None = None
    status: str = "pending"
    created_at: datetime
    updated_at: datetime


class RepoResponse(RepoBase):
    """Response model for a single repository."""

    class Config:
        from_attributes = True


class RepoListResponse(BaseModel):
    """Response model for listing repositories."""

    repos: list[RepoResponse]
    total: int
    page: int
    page_size: int


class RepoIngestionStatus(BaseModel):
    """Repository ingestion status."""

    repo_id: UUID
    owner: str
    name: str
    url: str
    latest_ingestion_id: UUID | None = None
    latest_ingestion_status: str | None = None
    latest_ingestion_started: datetime | None = None
    latest_ingestion_completed: datetime | None = None

    class Config:
        from_attributes = True
