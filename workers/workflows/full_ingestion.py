"""FullIngestion workflow - Re-ingest all data for a repository."""

from datetime import timedelta

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from workers.activities import (
        chunk_and_embed_code,
        ingest_github_issues,
        ingest_github_prs,
        upsert_vectors,
        save_ingestion_run,
    )


@workflow.defn
class FullIngestionWorkflow:
    """
    Workflow for running a full ingestion on an existing repository.

    This re-processes all data sources and updates the vector index.
    Creates a new LakeFS branch for this ingestion snapshot.
    """

    @workflow.run
    async def run(self, repo_id: str) -> dict:
        """Execute the full ingestion workflow."""
        workflow.logger.info(f"Starting full ingestion for repo {repo_id}")

        result = {
            "repo_id": repo_id,
            "status": "pending",
            "steps_completed": [],
        }

        try:
            # Step 1: Re-embed code at HEAD
            workflow.logger.info("Step 1: Re-embedding code")
            embed_result = await workflow.execute_activity(
                chunk_and_embed_code,
                args=[repo_id, None, "HEAD"],  # None git_path = use cached
                start_to_close_timeout=timedelta(hours=2),
                heartbeat_timeout=timedelta(minutes=5),
            )
            result["code_chunks"] = embed_result["chunk_count"]
            result["steps_completed"].append("embed_code")

            # Step 2: Re-ingest issues
            workflow.logger.info("Step 2: Re-ingesting issues")
            issues_result = await workflow.execute_activity(
                ingest_github_issues,
                args=[repo_id, None],  # None = fetch URL from DB
                start_to_close_timeout=timedelta(hours=1),
                heartbeat_timeout=timedelta(minutes=5),
            )
            result["issues_ingested"] = issues_result["count"]
            result["steps_completed"].append("ingest_issues")

            # Step 3: Re-ingest PRs
            workflow.logger.info("Step 3: Re-ingesting PRs")
            prs_result = await workflow.execute_activity(
                ingest_github_prs,
                args=[repo_id, None],
                start_to_close_timeout=timedelta(hours=1),
                heartbeat_timeout=timedelta(minutes=5),
            )
            result["prs_ingested"] = prs_result["count"]
            result["steps_completed"].append("ingest_prs")

            # Step 4: Save ingestion run
            workflow.logger.info("Step 4: Saving ingestion run")
            await workflow.execute_activity(
                save_ingestion_run,
                args=[
                    repo_id,
                    {
                        "status": "completed",
                        "type": "full",
                        "code_chunks": result.get("code_chunks", 0),
                        "issues": result.get("issues_ingested", 0),
                        "prs": result.get("prs_ingested", 0),
                    },
                ],
                start_to_close_timeout=timedelta(minutes=1),
            )
            result["steps_completed"].append("save_run")

            result["status"] = "completed"
            workflow.logger.info(f"Full ingestion completed for repo {repo_id}")

        except Exception as e:
            workflow.logger.error(f"Full ingestion failed: {e}")
            result["status"] = "failed"
            result["error"] = str(e)

        return result
