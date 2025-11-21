"""Benchmark endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.benchmarks import (
    BenchmarkResponse,
    BenchmarkListResponse,
    EvaluationRunCreate,
    EvaluationRunResponse,
)
from app.services.database import get_db
from app.services.temporal import start_evaluate_agent_workflow, start_extract_benchmarks_workflow

router = APIRouter()


@router.get("", response_model=BenchmarkListResponse)
async def list_benchmarks(
    repo_id: UUID | None = None,
    status: str | None = Query(None, description="Filter by status (active, disabled, invalid)"),
    difficulty: str | None = Query(None, description="Filter by difficulty (easy, medium, hard)"),
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """List benchmarks with optional filtering."""
    offset = (page - 1) * page_size

    # Build query
    query = select(BenchmarkModel)

    if repo_id:
        query = query.where(BenchmarkModel.repo_id == repo_id)
    if status:
        query = query.where(BenchmarkModel.status == status)
    if difficulty:
        query = query.where(BenchmarkModel.difficulty == difficulty)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()

    # Get benchmarks
    result = await db.execute(
        query.order_by(BenchmarkModel.merged_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    benchmarks = result.scalars().all()

    return BenchmarkListResponse(
        benchmarks=benchmarks,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{benchmark_id}", response_model=BenchmarkResponse)
async def get_benchmark(
    benchmark_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a specific benchmark."""
    result = await db.execute(
        select(BenchmarkModel).where(BenchmarkModel.id == benchmark_id)
    )
    benchmark = result.scalar_one_or_none()

    if not benchmark:
        raise HTTPException(status_code=404, detail="Benchmark not found")

    return benchmark


@router.post("/{benchmark_id}/evaluate", response_model=dict)
async def start_evaluation(
    benchmark_id: UUID,
    evaluation: EvaluationRunCreate,
    db: AsyncSession = Depends(get_db),
):
    """Start an agent evaluation on a benchmark."""
    # Verify benchmark exists
    result = await db.execute(
        select(BenchmarkModel).where(BenchmarkModel.id == benchmark_id)
    )
    benchmark = result.scalar_one_or_none()

    if not benchmark:
        raise HTTPException(status_code=404, detail="Benchmark not found")

    if benchmark.status != "active":
        raise HTTPException(
            status_code=400,
            detail=f"Benchmark is {benchmark.status}, cannot evaluate",
        )

    # Start evaluation workflow
    try:
        workflow_id = await start_evaluate_agent_workflow(
            benchmark_id,
            evaluation.agent_version,
            evaluation.agent_config,
        )
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Failed to start evaluation workflow: {e}",
        )

    return {
        "workflow_id": workflow_id,
        "benchmark_id": str(benchmark_id),
        "agent_version": evaluation.agent_version,
    }


@router.post("/extract/{repo_id}", response_model=dict)
async def extract_benchmarks(
    repo_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Start benchmark extraction for a repository."""
    # Verify repo exists
    from app.routers.repos import RepoModel

    result = await db.execute(select(RepoModel).where(RepoModel.id == repo_id))
    repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # Start extraction workflow
    try:
        workflow_id = await start_extract_benchmarks_workflow(repo_id)
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Failed to start extraction workflow: {e}",
        )

    return {
        "workflow_id": workflow_id,
        "repo_id": str(repo_id),
    }


# SQLAlchemy model
from sqlalchemy import Column, String, DateTime, Integer, Float, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, ARRAY
from sqlalchemy.sql import func as sql_func
import uuid

from app.services.database import Base


class BenchmarkModel(Base):
    """SQLAlchemy model for benchmarks table."""

    __tablename__ = "benchmarks"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repo_id = Column(PG_UUID(as_uuid=True), ForeignKey("repos.id", ondelete="CASCADE"), nullable=False)
    pre_fix_commit = Column(String, nullable=False)
    fix_commit = Column(String, nullable=False)
    merged_at = Column(DateTime(timezone=True), nullable=False)
    issue_url = Column(String, nullable=True)
    issue_number = Column(Integer, nullable=True)
    pr_url = Column(String, nullable=True)
    pr_number = Column(Integer, nullable=True)
    test_command = Column(String, nullable=True)
    test_files_changed = Column(ARRAY(String), nullable=True)
    src_files_changed = Column(ARRAY(String), nullable=True)
    commit_message = Column(String, nullable=True)
    status = Column(String, nullable=False, default="active")
    difficulty = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=sql_func.now())
    updated_at = Column(DateTime(timezone=True), server_default=sql_func.now(), onupdate=sql_func.now())


class EvaluationRunModel(Base):
    """SQLAlchemy model for evaluation_runs table."""

    __tablename__ = "evaluation_runs"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    benchmark_id = Column(PG_UUID(as_uuid=True), ForeignKey("benchmarks.id", ondelete="CASCADE"), nullable=False)
    agent_version = Column(String, nullable=False)
    agent_config = Column(String, nullable=True)  # JSON string
    succeeded = Column(Boolean, nullable=True)
    patch_similarity = Column(Float, nullable=True)
    exact_match = Column(Boolean, nullable=True)
    tests_passed = Column(Boolean, nullable=True)
    lakefs_replay_branch = Column(String, nullable=True)
    agent_patch = Column(String, nullable=True)
    real_patch = Column(String, nullable=True)
    logs_path = Column(String, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=sql_func.now())
