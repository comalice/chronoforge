# Architecture

ChronoForge is designed as a self-hosted platform with zero external dependencies. All ML inference runs locally, all data stays on your infrastructure.

## System Overview

```mermaid
graph TB
    subgraph Frontend
        WEB[React + Vite<br/>:3000]
    end

    subgraph API Layer
        API[FastAPI<br/>:8001]
    end

    subgraph Orchestration
        TEMP[Temporal Server<br/>:7233]
        TEMPUI[Temporal UI<br/>:8080]
        W1[Worker: Ingestion]
        W2[Worker: Evaluation]
    end

    subgraph Storage
        PG[(PostgreSQL<br/>:5432)]
        QD[(Qdrant<br/>:6333)]
        LFS[LakeFS<br/>:8000]
        MINIO[MinIO<br/>:9000]
    end

    subgraph ML
        TEI[TEI + NV-Embed-v2<br/>:8081]
        VLLM[vLLM (optional)<br/>:8082]
    end

    WEB --> API
    API --> TEMP
    API --> PG
    API --> QD
    TEMP --> W1
    TEMP --> W2
    W1 --> TEI
    W1 --> QD
    W1 --> LFS
    W2 --> TEI
    W2 --> QD
    LFS --> MINIO
```

## Core Design Principles

### 1. Deterministic Replay

Every ingestion run produces identical results. This is achieved through:

- **Immutable LakeFS commits** - Each ingestion creates a new branch with full Qdrant snapshot
- **Deterministic chunk hashing** - SHA-256 of content produces consistent vector IDs
- **Timestamp preservation** - `occurred_at` captures when information originally appeared

### 2. Zero External APIs

All ML inference is local:

- **Embeddings**: TEI (Text Embeddings Inference) with NV-Embed-v2
- **Summarization**: vLLM with Qwen3-70B-A3B (optional, for community data)
- **No calls to**: OpenAI, Anthropic, HuggingFace API, etc.

### 3. Temporal Filtering (Time Machine)

Every Qdrant vector payload contains `occurred_at`:

```json
{
  "chunk_hash": "sha256...",
  "source_type": "github_issue",
  "occurred_at": "2024-03-15T10:22:17Z",
  "content": "..."
}
```

Queries filter with `occurred_at < cutoff_date` to return only historical knowledge.

## Data Flow

### Repository Onboarding

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant T as Temporal
    participant W as Worker
    participant G as GitHub
    participant Q as Qdrant
    participant L as LakeFS

    U->>A: POST /repos {url}
    A->>T: Start OnboardRepoWorkflow
    T->>W: Execute activities
    W->>G: Clone repository
    W->>G: Fetch issues (GraphQL)
    W->>G: Fetch PRs (GraphQL)
    W->>W: Chunk code (Tree-sitter)
    W->>W: Generate embeddings (TEI)
    W->>Q: Upsert vectors
    W->>L: Commit snapshot
    W->>A: Workflow complete
    A->>U: 201 Created
```

### Time Machine Query

```mermaid
sequenceDiagram
    participant A as Agent
    participant API as FastAPI
    participant Q as Qdrant

    A->>API: GET /search?q=auth&cutoff=2023-06-15
    API->>API: Embed query with TEI
    API->>Q: Search with filter<br/>occurred_at < 2023-06-15
    Q->>API: Matching vectors
    API->>A: Results (only pre-cutoff data)
```

## Database Schemas

### PostgreSQL Tables

#### `repos`
```sql
CREATE TABLE repos (
    id UUID PRIMARY KEY,
    url TEXT NOT NULL,
    owner TEXT NOT NULL,
    name TEXT NOT NULL,
    default_branch TEXT DEFAULT 'main',
    last_ingested_commit TEXT,
    lakefs_repo_name TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

#### `benchmarks`
```sql
CREATE TABLE benchmarks (
    id UUID PRIMARY KEY,
    repo_id UUID REFERENCES repos(id),
    pre_fix_commit TEXT NOT NULL,      -- Bug version
    fix_commit TEXT NOT NULL,           -- Known solution
    merged_at TIMESTAMP NOT NULL,       -- Critical for time machine
    issue_url TEXT,
    pr_url TEXT,
    test_command TEXT,
    test_files_changed TEXT[],
    src_files_changed TEXT[],
    commit_message TEXT,
    status TEXT DEFAULT 'active',
    difficulty TEXT,                    -- easy/medium/hard
    created_at TIMESTAMP DEFAULT NOW()
);
```

### Qdrant Collections

One collection per repository: `{owner}_{name}_context`

Vector payload schema:
```json
{
  "chunk_hash": "sha256 of content",
  "source_type": "github_issue | pr_comment | code | discord | reddit",
  "source_id": "gh-issue-1234",
  "occurred_at": "2024-03-15T10:22:17Z",
  "ingested_at": "2025-11-20T03:11:02Z",
  "ingestion_run_id": "abc123",
  "repo_id": "uuid",
  "content": "raw text",
  "summary": "optional summary"
}
```

### LakeFS Structure

```
repo: {owner}-{name}
  branches:
    main                              → code (bare git repo)
    context/master                    → current context vectors
    context/ingest-2025-11-20--abc123 → immutable snapshot
```

## Worker Architecture

### Two Worker Types

| Worker | Task Queue | Purpose | Resources |
|--------|-----------|---------|-----------|
| **Ingestion** | `chronoforge-ingestion` | Clone repos, fetch issues, embed | CPU-bound |
| **Evaluation** | `chronoforge-eval` | Run agent sandboxes, compare patches | GPU + Docker socket |

### Temporal Workflows

1. **OnboardRepoWorkflow** - Initial repository ingestion
2. **FullIngestionWorkflow** - Incremental updates
3. **ExtractBenchmarksWorkflow** - Find fix commits, validate FAIL→PASS
4. **EvaluateAgentWorkflow** - Run agent in sandbox, score results

## Embedding Pipeline

```mermaid
graph LR
    A[Source Code] --> B[Tree-sitter Parser]
    B --> C[AST Chunks]
    C --> D[TEI Batch]
    D --> E[4096-dim Vectors]
    E --> F[Qdrant Upsert]

    G[Issues/PRs] --> H[Text Chunker]
    H --> D
```

### Chunking Strategy

- **Code**: Tree-sitter AST-aware splitting (functions, classes)
- **Text**: Sliding window with overlap (512 tokens, 64 overlap)
- **Max chunk size**: 8192 tokens (NV-Embed-v2 context window)

### Embedding Model

**NV-Embed-v2** via TEI:
- 4096 dimensions (Matryoshka: truncate to 1024/512 at query time)
- Instruction prefixes: `query:` / `passage:`
- OpenAI-compatible endpoint at `/v1/embeddings`

## Sandbox Architecture

Agent evaluation runs in isolated Docker containers:

```mermaid
graph TB
    subgraph Host
        TW[Temporal Worker]
        QD[(Qdrant)]
        API[FastAPI]
    end

    subgraph Sandbox Container
        AGENT[Agent Loop]
        TOOLS[Time Machine Tools]
        REPO[Repo @ pre_fix_commit]
    end

    TW --> |Create| Sandbox
    TOOLS --> |Query with cutoff| API
    API --> QD
    AGENT --> TOOLS
    AGENT --> REPO
```

Sandbox properties:
- `--network=none` (no external access)
- Read-only repo mount at `pre_fix_commit`
- Time machine tools with baked-in cutoff date
- All outputs logged to LakeFS evaluation branch

## Technology Choices

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Workflow engine | Temporal.io | Durable, event-sourced, survives restarts |
| Vector DB | Qdrant | Native datetime filtering, snapshot API |
| Object storage | LakeFS + MinIO | Git-like versioning, S3-compatible |
| Embeddings | NV-Embed-v2 | Best MTEB score (late 2025), Matryoshka |
| Code parsing | Tree-sitter | Language-aware AST chunking |
| API framework | FastAPI | Async, auto-OpenAPI, Pydantic validation |
| Frontend | React + Vite | Fast dev, modern tooling |

## Performance Considerations

- **Ingestion**: ~1 hour per medium repository (parallelizable)
- **Vector search**: O(1) with Qdrant timestamp index
- **Git operations**: Bare repos + sparse checkout (~10-20% disk vs full clone)
- **Embeddings**: TEI batching, ~1000 chunks/min on CPU, 10x on GPU
