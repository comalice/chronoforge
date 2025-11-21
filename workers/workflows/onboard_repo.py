"""OnboardRepo workflow - Initial repository setup and ingestion."""

from datetime import timedelta

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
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
    )


@workflow.defn
class OnboardRepoWorkflow:
    """
    Workflow for onboarding a new repository.

    Steps:
    1. Clone the repository
    2. Detect the default branch
    3. Create LakeFS repository
    4. Run full ingestion on HEAD
    5. Create Qdrant collection and index vectors
    """

    @workflow.run
    async def run(self, repo_id: str, repo_url: str) -> dict:
        """Execute the onboarding workflow."""
        workflow.logger.info(f"Starting onboard workflow for repo {repo_id}: {repo_url}")

        result = {
            "repo_id": repo_id,
            "status": "pending",
            "steps_completed": [],
        }

        try:
            # Step 1: Clone repository
            workflow.logger.info("Step 1: Cloning repository")
            clone_result = await workflow.execute_activity(
                clone_repository,
                args=[repo_id, repo_url],
                start_to_close_timeout=timedelta(minutes=30),
            )
            result["steps_completed"].append("clone")
            result["git_path"] = clone_result["git_path"]
            result["default_branch"] = clone_result.get("default_branch", "main")

            # Step 2: Detect default branch (if not already detected)
            workflow.logger.info("Step 2: Detecting default branch")
            branch_result = await workflow.execute_activity(
                detect_default_branch,
                args=[clone_result["git_path"]],
                start_to_close_timeout=timedelta(minutes=1),
            )
            result["default_branch"] = branch_result["default_branch"]
            result["steps_completed"].append("detect_branch")

            # Step 3: Create LakeFS repository
            workflow.logger.info("Step 3: Creating LakeFS repository")
            lakefs_result = await workflow.execute_activity(
                create_lakefs_repo,
                args=[repo_id, clone_result["git_path"]],
                start_to_close_timeout=timedelta(minutes=10),
            )
            result["lakefs_repo"] = lakefs_result["repo_name"]
            result["steps_completed"].append("create_lakefs")

            # Step 4: Create Qdrant collection
            workflow.logger.info("Step 4: Creating Qdrant collection")
            collection_result = await workflow.execute_activity(
                create_qdrant_collection,
                args=[repo_id],
                start_to_close_timeout=timedelta(minutes=5),
            )
            result["collection_name"] = collection_result["collection_name"]
            result["steps_completed"].append("create_collection")

            # Step 5: Chunk and embed code
            workflow.logger.info("Step 5: Chunking and embedding code")
            embed_result = await workflow.execute_activity(
                chunk_and_embed_code,
                args=[repo_id, clone_result["git_path"], "HEAD"],
                start_to_close_timeout=timedelta(hours=2),
                heartbeat_timeout=timedelta(minutes=5),
            )
            result["code_chunks"] = embed_result["chunk_count"]
            result["steps_completed"].append("embed_code")

            # Step 6: Ingest GitHub issues
            workflow.logger.info("Step 6: Ingesting GitHub issues")
            issues_result = await workflow.execute_activity(
                ingest_github_issues,
                args=[repo_id, repo_url],
                start_to_close_timeout=timedelta(hours=1),
                heartbeat_timeout=timedelta(minutes=5),
            )
            result["issues_ingested"] = issues_result["count"]
            result["steps_completed"].append("ingest_issues")

            # Step 7: Ingest GitHub PRs
            workflow.logger.info("Step 7: Ingesting GitHub PRs")
            prs_result = await workflow.execute_activity(
                ingest_github_prs,
                args=[repo_id, repo_url],
                start_to_close_timeout=timedelta(hours=1),
                heartbeat_timeout=timedelta(minutes=5),
            )
            result["prs_ingested"] = prs_result["count"]
            result["steps_completed"].append("ingest_prs")

            # Step 8: Save ingestion run record
            workflow.logger.info("Step 8: Saving ingestion run")
            await workflow.execute_activity(
                save_ingestion_run,
                args=[
                    repo_id,
                    {
                        "status": "completed",
                        "code_chunks": result.get("code_chunks", 0),
                        "issues": result.get("issues_ingested", 0),
                        "prs": result.get("prs_ingested", 0),
                    },
                ],
                start_to_close_timeout=timedelta(minutes=1),
            )
            result["steps_completed"].append("save_run")

            result["status"] = "completed"
            workflow.logger.info(f"Onboard workflow completed for repo {repo_id}")

        except Exception as e:
            workflow.logger.error(f"Onboard workflow failed: {e}")
            result["status"] = "failed"
            result["error"] = str(e)

        return result
