"""Sandbox activities for agent evaluation."""

import subprocess
import uuid
from datetime import datetime
from pathlib import Path

import asyncpg
from temporalio import activity

from workers.config import settings


@activity.defn
async def setup_sandbox(benchmark_id: str, agent_config: dict) -> dict:
    """
    Set up an isolated sandbox for agent evaluation.

    Creates a Docker container with:
    - Repository checked out at pre-fix commit
    - Time-machine retrieval tools configured
    - Network isolation
    """
    activity.logger.info(f"Setting up sandbox for benchmark {benchmark_id}")

    # Get benchmark details from database
    conn = await asyncpg.connect(
        settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    )

    try:
        benchmark = await conn.fetchrow(
            """
            SELECT b.*, r.url as repo_url, r.owner, r.name
            FROM benchmarks b
            JOIN repos r ON b.repo_id = r.id
            WHERE b.id = $1
            """,
            uuid.UUID(benchmark_id),
        )

        if not benchmark:
            raise ValueError(f"Benchmark not found: {benchmark_id}")

    finally:
        await conn.close()

    # Generate sandbox ID
    sandbox_id = f"sandbox-{benchmark_id[:8]}-{uuid.uuid4().hex[:8]}"

    # For now, just return the setup info
    # In production, this would spin up a Docker container
    # with --network=none and proper volume mounts

    return {
        "sandbox_id": sandbox_id,
        "pre_fix_commit": benchmark["pre_fix_commit"],
        "cutoff_time": benchmark["merged_at"].isoformat(),
        "repo_id": str(benchmark["repo_id"]),
        "repo_url": benchmark["repo_url"],
    }


@activity.defn
async def run_agent(
    sandbox_id: str,
    agent_version: str,
    agent_config: dict,
) -> dict:
    """
    Run the AI agent in the sandbox.

    The agent has access to:
    - Code at pre-fix commit
    - Time-machine search (only returns info from before cutoff)
    """
    activity.logger.info(f"Running agent {agent_version} in sandbox {sandbox_id}")

    # In production, this would:
    # 1. Start the agent container/process
    # 2. Provide time-machine tools
    # 3. Wait for agent to produce a patch
    # 4. Collect logs and artifacts

    # Placeholder - actual agent execution would go here
    # For now, return empty patch

    return {
        "patch": None,
        "logs_path": f"/logs/{sandbox_id}/agent.log",
        "error": "Agent execution not yet implemented",
    }


@activity.defn
async def evaluate_patch(
    benchmark_id: str,
    sandbox_id: str,
    agent_patch: str,
) -> dict:
    """
    Evaluate the agent's patch against the real fix.

    Computes:
    - Patch similarity (diff-based)
    - Exact match
    - Whether tests pass with agent's patch
    """
    activity.logger.info(f"Evaluating patch for benchmark {benchmark_id}")

    # Get the real fix from database
    conn = await asyncpg.connect(
        settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    )

    try:
        benchmark = await conn.fetchrow(
            "SELECT * FROM benchmarks WHERE id = $1",
            uuid.UUID(benchmark_id),
        )

        if not benchmark:
            raise ValueError(f"Benchmark not found: {benchmark_id}")

    finally:
        await conn.close()

    # Get the real patch from git
    git_path = Path(settings.git_cache_dir) / str(benchmark["repo_id"])

    result = subprocess.run(
        [
            "git",
            "diff",
            benchmark["pre_fix_commit"],
            benchmark["fix_commit"],
        ],
        cwd=git_path,
        capture_output=True,
        text=True,
    )

    real_patch = result.stdout if result.returncode == 0 else ""

    # Compute similarity (simple line-based comparison)
    similarity = compute_patch_similarity(agent_patch, real_patch)
    exact_match = agent_patch.strip() == real_patch.strip()

    # Test execution would go here
    tests_passed = False  # Placeholder

    return {
        "similarity": similarity,
        "exact_match": exact_match,
        "tests_passed": tests_passed,
        "real_patch": real_patch[:10000],  # Truncate for storage
    }


def compute_patch_similarity(patch1: str, patch2: str) -> float:
    """
    Compute similarity between two patches.

    Uses a simple line-based Jaccard similarity.
    """
    if not patch1 or not patch2:
        return 0.0

    lines1 = set(patch1.strip().split("\n"))
    lines2 = set(patch2.strip().split("\n"))

    # Remove empty lines and diff headers
    lines1 = {l for l in lines1 if l and not l.startswith(("---", "+++", "@@", "diff"))}
    lines2 = {l for l in lines2 if l and not l.startswith(("---", "+++", "@@", "diff"))}

    if not lines1 or not lines2:
        return 0.0

    intersection = len(lines1 & lines2)
    union = len(lines1 | lines2)

    return intersection / union if union > 0 else 0.0


@activity.defn
async def cleanup_sandbox(sandbox_id: str) -> dict:
    """
    Clean up the sandbox container and resources.
    """
    activity.logger.info(f"Cleaning up sandbox {sandbox_id}")

    # In production, this would:
    # 1. Stop and remove Docker container
    # 2. Archive logs to LakeFS
    # 3. Clean up temporary files

    return {"cleaned": True}
