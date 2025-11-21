"""Main entry point for Temporal workers."""

import asyncio
import logging

from temporalio.client import Client
from temporalio.worker import Worker

from workers.config import settings
from workers.workflows.onboard_repo import OnboardRepoWorkflow
from workers.workflows.full_ingestion import FullIngestionWorkflow
from workers.workflows.extract_benchmarks import ExtractBenchmarksWorkflow
from workers.workflows.evaluate_agent import EvaluateAgentWorkflow
from workers.activities import (
    clone_repository,
    detect_default_branch,
    create_lakefs_repo,
    chunk_and_embed_code,
    ingest_github_issues,
    ingest_github_prs,
    create_qdrant_collection,
    upsert_vectors,
    save_ingestion_run,
    find_fix_commits,
    validate_benchmark,
    save_benchmark,
    setup_sandbox,
    run_agent,
    evaluate_patch,
    cleanup_sandbox,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Task queues
INGESTION_TASK_QUEUE = "chronoforge-ingestion"
EVAL_TASK_QUEUE = "chronoforge-eval"


async def run_worker():
    """Run the Temporal worker."""
    logger.info(f"Connecting to Temporal at {settings.temporal_address}")

    client = await Client.connect(
        settings.temporal_address,
        namespace=settings.temporal_namespace,
    )

    # Determine which workflows/activities to run based on worker type
    if settings.worker_type == "ingestion":
        task_queue = INGESTION_TASK_QUEUE
        workflows = [
            OnboardRepoWorkflow,
            FullIngestionWorkflow,
            ExtractBenchmarksWorkflow,
        ]
        activities = [
            clone_repository,
            detect_default_branch,
            create_lakefs_repo,
            chunk_and_embed_code,
            ingest_github_issues,
            ingest_github_prs,
            create_qdrant_collection,
            upsert_vectors,
            save_ingestion_run,
            find_fix_commits,
            validate_benchmark,
            save_benchmark,
        ]
    else:  # eval worker
        task_queue = EVAL_TASK_QUEUE
        workflows = [EvaluateAgentWorkflow]
        activities = [
            setup_sandbox,
            run_agent,
            evaluate_patch,
            cleanup_sandbox,
        ]

    logger.info(f"Starting {settings.worker_type} worker on queue: {task_queue}")

    worker = Worker(
        client,
        task_queue=task_queue,
        workflows=workflows,
        activities=activities,
    )

    await worker.run()


def main():
    """Entry point."""
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
