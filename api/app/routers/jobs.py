"""Job management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.jobs import (
    JobResponse,
    JobListResponse,
    JobStatus,
    JobType,
    IngestionJobCreate,
)
from app.services.database import get_db
from app.services.temporal import (
    get_workflow_status,
    cancel_workflow,
    start_full_ingestion_workflow,
)
from app.routers.repos import RepoModel

router = APIRouter()


@router.get("/{workflow_id}", response_model=JobResponse)
async def get_job(workflow_id: str):
    """Get the status of a specific job/workflow."""
    try:
        status = await get_workflow_status(workflow_id)
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Failed to get workflow status: {e}",
        )

    # Map Temporal status to our status
    temporal_to_job_status = {
        "RUNNING": JobStatus.RUNNING,
        "COMPLETED": JobStatus.COMPLETED,
        "FAILED": JobStatus.FAILED,
        "CANCELED": JobStatus.CANCELLED,
        "CANCELLED": JobStatus.CANCELLED,
        "TERMINATED": JobStatus.CANCELLED,
        "TIMED_OUT": JobStatus.FAILED,
    }

    job_status = temporal_to_job_status.get(
        status.get("status", "UNKNOWN"),
        JobStatus.PENDING,
    )

    # Infer job type from workflow ID
    job_type = JobType.ONBOARD_REPO
    if "full-ingestion" in workflow_id:
        job_type = JobType.FULL_INGESTION
    elif "incremental" in workflow_id:
        job_type = JobType.INCREMENTAL_INGESTION
    elif "extract-benchmarks" in workflow_id:
        job_type = JobType.EXTRACT_BENCHMARKS
    elif "eval" in workflow_id:
        job_type = JobType.EVALUATE_AGENT

    return JobResponse(
        id=workflow_id,
        job_type=job_type,
        status=job_status,
        started_at=status.get("start_time"),
        completed_at=status.get("close_time"),
        error_message=status.get("error"),
    )


@router.post("/{workflow_id}/cancel")
async def cancel_job(workflow_id: str):
    """Cancel a running job/workflow."""
    try:
        await cancel_workflow(workflow_id)
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Failed to cancel workflow: {e}",
        )

    return {"status": "cancelled", "workflow_id": workflow_id}


@router.post("/ingestion", response_model=dict)
async def start_ingestion(
    request: IngestionJobCreate,
    db: AsyncSession = Depends(get_db),
):
    """Start an ingestion job for a repository."""
    # Verify repo exists
    result = await db.execute(select(RepoModel).where(RepoModel.id == request.repo_id))
    repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # Start workflow
    try:
        workflow_id = await start_full_ingestion_workflow(request.repo_id)
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Failed to start ingestion workflow: {e}",
        )

    return {
        "workflow_id": workflow_id,
        "repo_id": str(request.repo_id),
        "type": "full" if request.full else "incremental",
    }


# WebSocket for real-time job updates
class ConnectionManager:
    """Manages WebSocket connections for job updates."""

    def __init__(self):
        self.active_connections: dict[str, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, workflow_id: str):
        await websocket.accept()
        if workflow_id not in self.active_connections:
            self.active_connections[workflow_id] = []
        self.active_connections[workflow_id].append(websocket)

    def disconnect(self, websocket: WebSocket, workflow_id: str):
        if workflow_id in self.active_connections:
            self.active_connections[workflow_id].remove(websocket)
            if not self.active_connections[workflow_id]:
                del self.active_connections[workflow_id]

    async def broadcast(self, workflow_id: str, message: dict):
        if workflow_id in self.active_connections:
            for connection in self.active_connections[workflow_id]:
                await connection.send_json(message)


manager = ConnectionManager()


@router.websocket("/ws/{workflow_id}")
async def job_websocket(websocket: WebSocket, workflow_id: str):
    """
    WebSocket endpoint for real-time job status updates.

    Connect to receive live updates about a workflow's progress.
    """
    await manager.connect(websocket, workflow_id)
    try:
        # Send initial status
        status = await get_workflow_status(workflow_id)
        await websocket.send_json(status)

        # Keep connection alive and periodically update
        import asyncio

        while True:
            await asyncio.sleep(2)  # Poll every 2 seconds
            status = await get_workflow_status(workflow_id)
            await websocket.send_json(status)

            # Close if workflow is done
            if status.get("status") in ["COMPLETED", "FAILED", "CANCELED", "TERMINATED"]:
                break

    except WebSocketDisconnect:
        manager.disconnect(websocket, workflow_id)
    except Exception:
        manager.disconnect(websocket, workflow_id)
