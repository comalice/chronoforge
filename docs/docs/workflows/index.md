# Temporal Workflows

ChronoForge uses [Temporal.io](https://temporal.io) for durable workflow orchestration. Workflows survive container restarts, handle retries automatically, and provide full observability.

## Overview

| Workflow | Purpose | Task Queue |
|----------|---------|------------|
| [OnboardRepoWorkflow](onboard-repo.md) | Initial repository ingestion | `chronoforge-ingestion` |
| FullIngestionWorkflow | Incremental updates | `chronoforge-ingestion` |
| [ExtractBenchmarksWorkflow](extract-benchmarks.md) | Find and validate fix commits | `chronoforge-ingestion` |
| [EvaluateAgentWorkflow](evaluate-agent.md) | Run agent in sandbox | `chronoforge-eval` |

## Monitoring

Access the Temporal UI at [http://localhost:8080](http://localhost:8080) to:

- View running and completed workflows
- Inspect activity execution and payloads
- Debug failures with full event history
- Manually retry failed activities

## Architecture

```mermaid
graph TB
    API[FastAPI] --> |Start workflow| TS[Temporal Server]
    TS --> |Dispatch| WI[Worker: Ingestion]
    TS --> |Dispatch| WE[Worker: Eval]
    WI --> |Execute| A1[Git Activities]
    WI --> |Execute| A2[GitHub Activities]
    WI --> |Execute| A3[Embedding Activities]
    WE --> |Execute| A4[Sandbox Activities]
```

## Task Queues

### `chronoforge-ingestion`
- **Workers**: `worker-ingestion` container
- **Activities**: Git clone, GitHub GraphQL, TEI embeddings, Qdrant upserts
- **Resources**: CPU-bound, network I/O

### `chronoforge-eval`
- **Workers**: `worker-eval` container
- **Activities**: Docker sandbox creation, agent execution, patch comparison
- **Resources**: GPU access, Docker socket mount

## Activity Patterns

All activities follow these patterns:

```python
@activity.defn
async def example_activity(input: ActivityInput) -> ActivityOutput:
    """Activity docstring.

    Args:
        input: Validated Pydantic model

    Returns:
        Result as Pydantic model
    """
    # Heartbeat for long-running activities
    activity.heartbeat("Processing...")

    # Actual work
    result = await do_work(input)

    return ActivityOutput(data=result)
```

### Timeouts

- `start_to_close_timeout`: Maximum activity duration
- `heartbeat_timeout`: Maximum time between heartbeats
- `schedule_to_start_timeout`: Time waiting in queue

### Retries

Activities automatically retry on transient failures:
- Network errors
- Rate limits (with backoff)
- Temporary service unavailability

Non-retryable errors (validation, not found) fail immediately.
