"""Temporal workflow service."""

from typing import Any
from uuid import UUID

from temporalio.client import Client, WorkflowHandle

from app.config import settings


# Global client (initialized on startup)
temporal_client: Client | None = None


async def init_temporal() -> None:
    """Initialize Temporal client."""
    global temporal_client
    temporal_client = await Client.connect(
        settings.temporal_address,
        namespace=settings.temporal_namespace,
    )


async def close_temporal() -> None:
    """Close Temporal client."""
    global temporal_client
    # Temporal client doesn't need explicit closing, but we clear the reference
    temporal_client = None


def get_temporal() -> Client:
    """Get Temporal client instance."""
    if temporal_client is None:
        raise RuntimeError("Temporal not initialized")
    return temporal_client


# Workflow task queues
INGESTION_TASK_QUEUE = "chronoforge-ingestion"
EVAL_TASK_QUEUE = "chronoforge-eval"


async def start_onboard_repo_workflow(
    repo_id: UUID,
    repo_url: str,
) -> str:
    """Start the OnboardRepo workflow."""
    client = get_temporal()

    workflow_id = f"onboard-repo-{repo_id}"

    handle = await client.start_workflow(
        "OnboardRepoWorkflow",
        args=[str(repo_id), repo_url],
        id=workflow_id,
        task_queue=INGESTION_TASK_QUEUE,
    )

    return handle.id


async def start_full_ingestion_workflow(
    repo_id: UUID,
) -> str:
    """Start a full ingestion workflow."""
    client = get_temporal()

    workflow_id = f"full-ingestion-{repo_id}-{int(__import__('time').time())}"

    handle = await client.start_workflow(
        "FullIngestionWorkflow",
        args=[str(repo_id)],
        id=workflow_id,
        task_queue=INGESTION_TASK_QUEUE,
    )

    return handle.id


async def start_extract_benchmarks_workflow(
    repo_id: UUID,
) -> str:
    """Start the benchmark extraction workflow."""
    client = get_temporal()

    workflow_id = f"extract-benchmarks-{repo_id}-{int(__import__('time').time())}"

    handle = await client.start_workflow(
        "ExtractBenchmarksWorkflow",
        args=[str(repo_id)],
        id=workflow_id,
        task_queue=INGESTION_TASK_QUEUE,
    )

    return handle.id


async def start_evaluate_agent_workflow(
    benchmark_id: UUID,
    agent_version: str,
    agent_config: dict | None = None,
) -> str:
    """Start an agent evaluation workflow."""
    client = get_temporal()

    workflow_id = f"eval-{benchmark_id}-{agent_version}-{int(__import__('time').time())}"

    handle = await client.start_workflow(
        "EvaluateAgentWorkflow",
        args=[str(benchmark_id), agent_version, agent_config or {}],
        id=workflow_id,
        task_queue=EVAL_TASK_QUEUE,
    )

    return handle.id


async def get_workflow_status(workflow_id: str) -> dict[str, Any]:
    """Get the status of a workflow."""
    client = get_temporal()

    handle = client.get_workflow_handle(workflow_id)

    try:
        describe = await handle.describe()

        return {
            "id": workflow_id,
            "status": describe.status.name,
            "start_time": describe.start_time,
            "close_time": describe.close_time,
            "execution_time": describe.execution_time,
        }
    except Exception as e:
        return {
            "id": workflow_id,
            "status": "UNKNOWN",
            "error": str(e),
        }


async def cancel_workflow(workflow_id: str) -> None:
    """Cancel a running workflow."""
    client = get_temporal()
    handle = client.get_workflow_handle(workflow_id)
    await handle.cancel()
