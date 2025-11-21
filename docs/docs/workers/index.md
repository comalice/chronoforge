# Workers

Temporal workers execute workflows and activities for data ingestion and agent evaluation.

## Worker Types

| Worker | Container | Task Queue | Purpose |
|--------|-----------|------------|---------|
| Ingestion | `worker-ingestion` | `chronoforge-ingestion` | Clone repos, fetch data, embed |
| Evaluation | `worker-eval` | `chronoforge-eval` | Run agent sandboxes |

## Architecture

```mermaid
graph TB
    TS[Temporal Server] --> |Poll| WI[Worker: Ingestion]
    TS --> |Poll| WE[Worker: Evaluation]

    subgraph Ingestion Worker
        WI --> GA[Git Activities]
        WI --> GHA[GitHub Activities]
        WI --> EA[Embedding Activities]
        WI --> QA[Qdrant Activities]
        WI --> LA[LakeFS Activities]
    end

    subgraph Eval Worker
        WE --> SA[Sandbox Activities]
        WE --> BA[Benchmark Activities]
    end
```

## Configuration

Workers are configured via environment variables:

```bash
TEMPORAL_ADDRESS=localhost:7233
TEMPORAL_NAMESPACE=default
WORKER_TYPE=ingestion  # or "eval"

# For ingestion workers
TEI_URL=http://localhost:8081
QDRANT_URL=http://localhost:6333
LAKEFS_ENDPOINT=http://localhost:8000

# For eval workers (additional)
DOCKER_HOST=unix:///var/run/docker.sock
```

## Activity Modules

- [Activities](activities.md) - All activity implementations

## Running Workers

Workers start automatically with `make dev`. For manual control:

```bash
# Start ingestion worker
docker compose -f docker/docker-compose.yml up worker-ingestion

# Start eval worker
docker compose -f docker/docker-compose.yml up worker-eval

# View worker logs
make logs-workers
```

## Scaling

Scale workers horizontally for throughput:

```bash
docker compose -f docker/docker-compose.yml up --scale worker-ingestion=3
```

Each worker instance polls the same task queue; Temporal distributes work automatically.
