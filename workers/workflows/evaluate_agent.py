"""EvaluateAgent workflow - Run an AI agent on a benchmark with time-travel constraints."""

from datetime import timedelta

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from workers.activities import (
        setup_sandbox,
        run_agent,
        evaluate_patch,
        cleanup_sandbox,
    )


@workflow.defn
class EvaluateAgentWorkflow:
    """
    Workflow for evaluating an AI agent on a historical bug.

    The agent is placed in a "time machine" where:
    - Code is at the pre-fix commit
    - Context search is filtered to only return information that existed
      before the fix was merged

    Steps:
    1. Set up isolated sandbox with repo at pre-fix commit
    2. Run agent with time-machine retrieval tools
    3. Evaluate the agent's patch against the real fix
    4. Clean up sandbox
    """

    @workflow.run
    async def run(
        self,
        benchmark_id: str,
        agent_version: str,
        agent_config: dict,
    ) -> dict:
        """Execute the agent evaluation workflow."""
        workflow.logger.info(
            f"Starting evaluation: benchmark={benchmark_id}, agent={agent_version}"
        )

        result = {
            "benchmark_id": benchmark_id,
            "agent_version": agent_version,
            "status": "pending",
            "succeeded": None,
            "patch_similarity": None,
            "exact_match": None,
            "tests_passed": None,
        }

        sandbox_id = None

        try:
            # Step 1: Set up sandbox
            workflow.logger.info("Step 1: Setting up sandbox")
            sandbox_result = await workflow.execute_activity(
                setup_sandbox,
                args=[benchmark_id, agent_config],
                start_to_close_timeout=timedelta(minutes=10),
            )
            sandbox_id = sandbox_result["sandbox_id"]
            result["sandbox_id"] = sandbox_id
            result["pre_fix_commit"] = sandbox_result["pre_fix_commit"]
            result["cutoff_time"] = sandbox_result["cutoff_time"]

            # Step 2: Run agent
            workflow.logger.info("Step 2: Running agent")
            agent_result = await workflow.execute_activity(
                run_agent,
                args=[sandbox_id, agent_version, agent_config],
                start_to_close_timeout=timedelta(hours=1),
                heartbeat_timeout=timedelta(minutes=5),
            )
            result["agent_patch"] = agent_result.get("patch")
            result["agent_logs"] = agent_result.get("logs_path")

            if not agent_result.get("patch"):
                workflow.logger.warning("Agent did not produce a patch")
                result["status"] = "completed"
                result["succeeded"] = False
                result["error"] = "No patch produced"
            else:
                # Step 3: Evaluate patch
                workflow.logger.info("Step 3: Evaluating patch")
                eval_result = await workflow.execute_activity(
                    evaluate_patch,
                    args=[
                        benchmark_id,
                        sandbox_id,
                        agent_result["patch"],
                    ],
                    start_to_close_timeout=timedelta(minutes=30),
                )
                result["patch_similarity"] = eval_result["similarity"]
                result["exact_match"] = eval_result["exact_match"]
                result["tests_passed"] = eval_result["tests_passed"]
                result["succeeded"] = eval_result["tests_passed"]
                result["real_patch"] = eval_result.get("real_patch")

            result["status"] = "completed"
            workflow.logger.info(
                f"Evaluation completed: similarity={result.get('patch_similarity')}, "
                f"tests_passed={result.get('tests_passed')}"
            )

        except Exception as e:
            workflow.logger.error(f"Evaluation failed: {e}")
            result["status"] = "failed"
            result["succeeded"] = False
            result["error"] = str(e)

        finally:
            # Step 4: Cleanup sandbox
            if sandbox_id:
                workflow.logger.info("Step 4: Cleaning up sandbox")
                try:
                    await workflow.execute_activity(
                        cleanup_sandbox,
                        args=[sandbox_id],
                        start_to_close_timeout=timedelta(minutes=5),
                    )
                except Exception as e:
                    workflow.logger.warning(f"Sandbox cleanup failed: {e}")

        return result
