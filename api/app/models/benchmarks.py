"""Benchmark models."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class BenchmarkBase(BaseModel):
    """Base benchmark model."""

    id: UUID
    repo_id: UUID
    pre_fix_commit: str
    fix_commit: str
    merged_at: datetime
    issue_url: str | None = None
    issue_number: int | None = None
    pr_url: str | None = None
    pr_number: int | None = None
    test_command: str | None = None
    test_files_changed: list[str] | None = None
    src_files_changed: list[str] | None = None
    commit_message: str | None = None
    status: str = "active"
    difficulty: str | None = None
    created_at: datetime
    updated_at: datetime


class BenchmarkResponse(BenchmarkBase):
    """Response model for a single benchmark."""

    # Extended fields from summary view
    owner: str | None = None
    repo_name: str | None = None
    repo_url: str | None = None
    evaluation_count: int = 0
    success_count: int = 0
    avg_patch_similarity: float | None = None

    class Config:
        from_attributes = True


class BenchmarkListResponse(BaseModel):
    """Response model for listing benchmarks."""

    benchmarks: list[BenchmarkResponse]
    total: int
    page: int
    page_size: int


class EvaluationRunCreate(BaseModel):
    """Request model for creating an evaluation run."""

    benchmark_id: UUID
    agent_version: str
    agent_config: dict | None = None


class EvaluationRunBase(BaseModel):
    """Base evaluation run model."""

    id: UUID
    benchmark_id: UUID
    agent_version: str
    agent_config: dict | None = None
    succeeded: bool | None = None
    patch_similarity: float | None = None
    exact_match: bool | None = None
    tests_passed: bool | None = None
    lakefs_replay_branch: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime


class EvaluationRunResponse(EvaluationRunBase):
    """Response model for an evaluation run."""

    class Config:
        from_attributes = True
