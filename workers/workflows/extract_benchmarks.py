"""ExtractBenchmarks workflow - Discover historical bugs as evaluation benchmarks."""

from datetime import timedelta

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from workers.activities import (
        find_fix_commits,
        validate_benchmark,
        save_benchmark,
    )


@workflow.defn
class ExtractBenchmarksWorkflow:
    """
    Workflow for extracting benchmarks from git history.

    Steps:
    1. Find commits that look like bug fixes
    2. For each candidate:
       - Checkout parent commit, run tests (expect failure)
       - Checkout fix commit, run tests (expect pass)
       - If valid, save as benchmark
    """

    @workflow.run
    async def run(self, repo_id: str) -> dict:
        """Execute the benchmark extraction workflow."""
        workflow.logger.info(f"Starting benchmark extraction for repo {repo_id}")

        result = {
            "repo_id": repo_id,
            "status": "pending",
            "candidates_found": 0,
            "benchmarks_created": 0,
            "invalid_candidates": 0,
        }

        try:
            # Step 1: Find fix commits
            workflow.logger.info("Step 1: Finding fix commits")
            candidates = await workflow.execute_activity(
                find_fix_commits,
                args=[repo_id],
                start_to_close_timeout=timedelta(minutes=30),
                heartbeat_timeout=timedelta(minutes=5),
            )
            result["candidates_found"] = len(candidates)
            workflow.logger.info(f"Found {len(candidates)} candidate fix commits")

            # Step 2: Validate each candidate
            for i, candidate in enumerate(candidates):
                workflow.logger.info(
                    f"Validating candidate {i + 1}/{len(candidates)}: {candidate['fix_commit'][:8]}"
                )

                try:
                    validation = await workflow.execute_activity(
                        validate_benchmark,
                        args=[repo_id, candidate],
                        start_to_close_timeout=timedelta(minutes=30),
                        heartbeat_timeout=timedelta(minutes=10),
                    )

                    if validation["is_valid"]:
                        # Save as benchmark
                        await workflow.execute_activity(
                            save_benchmark,
                            args=[
                                repo_id,
                                {
                                    **candidate,
                                    **validation,
                                },
                            ],
                            start_to_close_timeout=timedelta(minutes=1),
                        )
                        result["benchmarks_created"] += 1
                        workflow.logger.info(
                            f"Created benchmark for {candidate['fix_commit'][:8]}"
                        )
                    else:
                        result["invalid_candidates"] += 1
                        workflow.logger.info(
                            f"Invalid candidate {candidate['fix_commit'][:8]}: {validation.get('reason')}"
                        )

                except Exception as e:
                    workflow.logger.warning(
                        f"Failed to validate {candidate['fix_commit'][:8]}: {e}"
                    )
                    result["invalid_candidates"] += 1

            result["status"] = "completed"
            workflow.logger.info(
                f"Benchmark extraction completed: {result['benchmarks_created']} benchmarks created"
            )

        except Exception as e:
            workflow.logger.error(f"Benchmark extraction failed: {e}")
            result["status"] = "failed"
            result["error"] = str(e)

        return result
