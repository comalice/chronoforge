"""Job models for workflow tracking."""

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel


class JobStatus(str, Enum):
    """Job status enum."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobType(str, Enum):
    """Job type enum."""

    ONBOARD_REPO = "onboard_repo"
    FULL_INGESTION = "full_ingestion"
    INCREMENTAL_INGESTION = "incremental_ingestion"
    EXTRACT_BENCHMARKS = "extract_benchmarks"
    EVALUATE_AGENT = "evaluate_agent"


class IngestionJobCreate(BaseModel):
    """Request model for creating an ingestion job."""

    repo_id: UUID
    full: bool = False  # Full vs incremental ingestion


class BenchmarkExtractionJobCreate(BaseModel):
    """Request model for creating a benchmark extraction job."""

    repo_id: UUID


class JobResponse(BaseModel):
    """Response model for a job."""

    id: str  # Temporal workflow ID
    job_type: JobType
    status: JobStatus
    repo_id: UUID | None = None
    benchmark_id: UUID | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None
    progress: dict | None = None  # Workflow-specific progress info


class JobListResponse(BaseModel):
    """Response model for listing jobs."""

    jobs: list[JobResponse]
    total: int
