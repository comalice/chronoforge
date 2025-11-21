"""Database activities for persisting workflow results."""

import asyncio
from datetime import datetime, timezone
from uuid import UUID

import asyncpg
from temporalio import activity

from workers.config import settings


async def get_db_connection():
    """Get a database connection."""
    # Parse the SQLAlchemy URL to asyncpg format
    url = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    return await asyncpg.connect(url)


@activity.defn
async def save_ingestion_run(repo_id: str, run_data: dict) -> dict:
    """
    Save an ingestion run record to the database.
    """
    activity.logger.info(f"Saving ingestion run for repo {repo_id}")

    conn = await get_db_connection()

    try:
        now = datetime.now(timezone.utc)

        await conn.execute(
            """
            INSERT INTO ingestion_runs (
                repo_id, status, started_at, completed_at, manifest_json
            ) VALUES ($1, $2, $3, $4, $5)
            """,
            UUID(repo_id),
            run_data.get("status", "completed"),
            now,
            now,
            run_data,
        )

        # Update repo's last_ingested_commit if provided
        if "commit" in run_data:
            await conn.execute(
                """
                UPDATE repos SET last_ingested_commit = $1, updated_at = $2
                WHERE id = $3
                """,
                run_data["commit"],
                now,
                UUID(repo_id),
            )

    finally:
        await conn.close()

    return {"saved": True}


@activity.defn
async def save_benchmark(repo_id: str, benchmark_data: dict) -> dict:
    """
    Save a benchmark record to the database.
    """
    activity.logger.info(
        f"Saving benchmark for repo {repo_id}: {benchmark_data['fix_commit'][:8]}"
    )

    conn = await get_db_connection()

    try:
        await conn.execute(
            """
            INSERT INTO benchmarks (
                repo_id, pre_fix_commit, fix_commit, merged_at,
                issue_number, test_command, commit_message,
                test_files_changed, src_files_changed, status
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            ON CONFLICT (repo_id, fix_commit) DO UPDATE SET
                test_command = EXCLUDED.test_command,
                status = EXCLUDED.status,
                updated_at = NOW()
            """,
            UUID(repo_id),
            benchmark_data["pre_fix_commit"],
            benchmark_data["fix_commit"],
            datetime.fromisoformat(
                benchmark_data["merged_at"].replace("Z", "+00:00")
            ),
            benchmark_data.get("issue_number"),
            benchmark_data.get("test_command"),
            benchmark_data.get("commit_message"),
            benchmark_data.get("test_files_changed", []),
            benchmark_data.get("src_files_changed", []),
            "active",
        )

    finally:
        await conn.close()

    return {"saved": True}
