# ChronoForge

**Time-travel-capable knowledge lake for AI coding agents**

ChronoForge is a self-hosted platform that enables automatic bug triage by placing AI agents in historical bug contexts—before fixes were applied. It ingests your codebase, GitHub issues, and PRs, then provides a "time machine" API that returns only information available at any given point in history.

## Key Features

- **Time Machine API** - Query code and context as it existed at any point in history
- **Automatic Benchmark Extraction** - Discovers fix commits and creates reproducible bug scenarios
- **Agent Evaluation** - Run AI agents against historical bugs to measure performance
- **Zero External Dependencies** - All ML models run locally (TEI, vLLM)
- **Deterministic Replay** - Every ingestion is reproducible with immutable LakeFS snapshots

## Quick Start

```bash
make setup    # First-time setup
make dev      # Start all services
```

Then visit:

- **Web UI**: [http://localhost:3000](http://localhost:3000)
- **API Docs**: [http://localhost:8001/docs](http://localhost:8001/docs)
- **Temporal UI**: [http://localhost:8080](http://localhost:8080)

## How It Works

```mermaid
graph LR
    A[GitHub Repo] --> B[Temporal Workflow]
    B --> C[Code Chunking]
    B --> D[Issue Ingestion]
    B --> E[PR Ingestion]
    C --> F[TEI Embeddings]
    D --> F
    E --> F
    F --> G[Qdrant Vectors]
    G --> H[Time Machine API]
    H --> I[Agent Evaluation]
```

1. **Onboard** - Clone a repository and ingest all code, issues, and PRs
2. **Index** - Chunk code with Tree-sitter, embed with NV-Embed-v2, store in Qdrant
3. **Extract Benchmarks** - Find fix commits, validate with FAIL→PASS test pattern
4. **Evaluate** - Run agents at historical points, compare patches to known fixes

## Architecture Overview

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Orchestration** | Temporal.io | Durable workflows for ingestion & evaluation |
| **Vector Search** | Qdrant | Timestamp-filtered semantic search |
| **Data Lake** | LakeFS + MinIO | Git-like versioning over object storage |
| **Database** | PostgreSQL | Metadata, timelines, benchmarks |
| **Embeddings** | TEI + NV-Embed-v2 | Semantic embeddings |
| **API** | FastAPI | REST API with async/await |
| **Frontend** | React + Vite | Modern dashboard UI |

## Documentation Sections

<div class="grid cards" markdown>

-   :material-rocket-launch: **[Getting Started](getting-started.md)**

    ---

    Install dependencies, configure environment, and run your first ingestion

-   :material-sitemap: **[Architecture](architecture.md)**

    ---

    Deep dive into system design, data flows, and key patterns

-   :material-cog: **[Workflows](workflows/index.md)**

    ---

    Temporal workflow documentation for onboarding, benchmarks, and evaluation

-   :material-api: **[API Reference](reference/index.md)**

    ---

    Auto-generated API documentation from Python docstrings

</div>
