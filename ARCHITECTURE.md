# ChronoForge Refinement Addendum  
**Date: November 20, 2025**  
**Author: Technical Refinement Pass**  
**Goal:** Make concrete, simplicity-first technical decisions that lock in implementation details while preserving the original mission (zero future leakage, full self-hosting, deterministic replay, <$250/mo hardware).

## 1. Guiding Rules for All Decisions
- **Prefer battle-tested, boring tech** over shiny/new unless the new thing is strictly required for the mission.
- **Minimize moving parts** → one language per layer where possible.
- **Everything must be docker-compose’able** on a single beefy server (96–128 GB RAM, 24–32 cores, 2–4 × RTX 4090/equivalent).
- **Determinism trumps throughput** (we can always add workers; we can’t fix non-determinism).
- **No external SaaS** (not even for embeddings or summarization).

## 2. Embedding Model (Final Choice)
**Decision:** Primary = `nvidia/NV-Embed-v2` (best MTEB score as of late 2025, 7B-class, Matryoshka support).  
Fallback/small = `Qwen/Qwen3-Embedding-8B` or the 0.6B variant if GPU memory is tight.

**Rationale:**  
- NV-Embed-v2 is still the open-weight MTEB leader in Nov 2025.  
- Supports instruction prefixes (“query:” / “passage:”) → better retrieval quality.  
- Matryoshka (MRL) → we embed once at 4096-dim and truncate to 1024 or 512 at query time → huge storage/win.  
- Fully local, Apache 2.0 license.

**Inference stack:** HuggingFace Text-Embeddings-Inference (TEI) in pooled-batch mode.  
Why TEI over vLLM?  
- Built exactly for embedding models (dynamic batching, pooled workers, prefix handling, MRL slicing).  
- Lower memory overhead and better throughput on pure embedding workloads than vLLM’s embedding endpoint.

Deployment: one TEI container per GPU, exposed on OpenAI-compatible /v1/embeddings endpoint.

## 3. Summarization Model (Community Chatter)
**Decision:** `Qwen/Qwen3-70B-A3B` (MoE, ~24B active params) via vLLM.

**Rationale:**  
- Best open summarization quality in 2025 on long-context noisy data (Discord exports, Reddit threads).  
- MoE is cheap to run (70B-class quality at ~24B inference cost).  
- vLLM gives us paged attention + extremely high throughput for the nightly summarization jobs.

We only summarize community sources (Discord/Reddit/HN) → volume is low enough that even a single 4090 can finish nightly jobs in <2 h.

## 4. Ingestion Granularity & LakeFS Layout (Simplification)
Original spec had one giant LakeFS commit per full ingestion run. This blows up Qdrant collections over time.

**Refined layout (per repo):**

```
repo: <owner>-<name>
  branches:
    main                → code (git bare repo mirrored here via lakefs hooks)
    context/master      → current context vectors + raw JSONL
    context/ingest-2025-11-20--abc123 → immutable snapshot of Qdrant dump + raw files for this run
```

**Key changes:**
- Code lives in LakeFS main as an actual git repository (lakefs supports git-over-s3 natively via hooks). This gives us zero-cost historical code access.
- Context is versioned separately.
- Every ingestion run creates a new context branch + a full Qdrant collection export (via Qdrant snapshot API) committed to that branch → 100% reproducible restore.
- Qdrant production collection is always loaded from the latest context branch snapshot on worker start (fast, <30 s).

This keeps the hot Qdrant instance exactly one version (current knowledge) while giving perfect reproducibility.

## 5. Qdrant Schema (Locked In)
One collection per repo: `<owner>_<name>_context`

Payload for every point:

```json
{
  "chunk_hash": "sha256...",          // deterministic ID
  "source_type": "github_issue" | "pr_comment" | "discord" | "reddit" | ...,
  "source_id": "gh-issue-1234",
  "occurred_at": "2024-03-15T10:22:17Z",   // RFC3339 string (Qdrant natively parses)
  "ingested_at": "2025-11-20T03:11:02Z",
  "ingestion_run_id": "abc123",
  "repo_id": UUID,
  "content": "original raw text",          // optional, for debugging
  "summary": "..."                         // only for community sources
}
```

Filters used in replay:

```json
{
  "must": [
    { "key": "occurred_at", "range": { "lt": "2023-07-12T08:41:00Z" } }
  ]
}
```

Index `occurred_at` as a datetime payload index → O(1) temporal filtering.

## 6. Time Machine Retrieval Proxy (Simplest Possible)
We do NOT try to intercept arbitrary agent tool calls.

Instead we force the agent framework (we’ll pick one) to use our custom retriever classes:

- `time_machine_code_retriever(benchmark_cutoff: datetime) → returns git show <pre_fix_commit>:path`
- `time_machine_vector_search(query, cutoff_datetime, k=20)`

The agent prompt will contain explicit instructions:

```
You are in a time machine. The current date is {cutoff_date}.
You MUST use the provided tools time_machine_code_retriever and time_machine_vector_search for any file contents or background knowledge.
NEVER guess file contents from future knowledge.
```

We will standardize on **OpenWebUI + OpenAI-compatible chat endpoint** as the agent runtime (supports custom tools, function calling, and easy sandboxing).

## 7. Sandbox / Replay Environment
**Decision:** Firecracker microVMs via Google’s gVisor-based firejail or simply Docker with --network=none + volume mounts.

Why not full VM? Startup time <15 s target → Docker is enough.

Each evaluation run:
1. Temporal worker spins a new Docker container from image `chronoforge/agent-sandbox:latest`.
2. Mounts:
   - repo git checkout at pre_fix_commit (read-only)
   - /tools containing our Python retrieval client that talks back to host Qdrant/FastAPI with the cutoff baked in
3. Runs OpenWebUI backend + agent loop inside the container.
4. All outputs logged + final patch written to a volume that gets committed to a new LakeFS evaluation branch.

## 8. Benchmark Extraction Refinements
- Use simple regex + git log --grep="fix|resolve|bug|issue" -i --no-merges
- For each candidate fix commit:
  - git checkout fix^ && run test_command → expect failure on at least one test
  - git checkout fix && run test_command → expect clean pass
  - At least one test file or src file changed
- Auto-link to GitHub issue via “fixes #123” or “closes #123” conventional commit parsing
- Store merged_at = author date of the fix commit (good enough; real merge date requires API)

## 9. Updated Minimal docker-compose Stack (Single Server)
```yaml
services:
  minio:
  lakefs:
  postgres:
  temporal:
  temporal-worker-ingestion:  # Python workers
  temporal-worker-eval:       # heavier, multi-GPU
  qdrant:
  tei-nv-embed-0:
  tei-nv-embed-1:  # if multi-GPU
  vllm-qwen3-70b:
  fastapi:
  nextjs:
```

Everything in one compose file, 2–3 GB total image footprint.

## 10. Phase 1 Deliverables (Next 2 Weeks) – Locked Scope
1. docker-compose with MinIO + LakeFS + Postgres + Temporal + Qdrant + TEI (NV-Embed-v2)
2. OnboardRepoWorkflow that:
   - clones GitHub repo into LakeFS main as bare repo
   - runs full code chunking + embedding of HEAD
   - creates first context branch with Qdrant snapshot
3. Basic FastAPI endpoint: GET /repos/{owner}/{name}/search?q=…&cutoff=2023-07-12T00:00:00Z
4. Simple benchmark extractor CLI that populates postgres for one repo (e.g., langchain)

---

## 11. Structured Code Intelligence Layer (Addendum, Simplified)
**Date: November 21, 2025**
**Goal:** Maximize agent effectiveness with minimal added complexity.

See `SPEC_MCP.md` for full specification.

### 11.1 Design Principles

1. **No new containers** - MCP routes added to existing FastAPI
2. **Minimal storage** - Only persist symbols (cheap to extract, expensive to search)
3. **On-demand parsing** - Call graphs, imports computed at query time via tree-sitter
4. **Few tools, high value** - 8 tools covering 95% of use cases

### 11.2 Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                       Agent Sandbox                              │
│   Agent ──HTTP──► FastAPI :8001/mcp/*                           │
│                   (X-Sandbox-ID header)                          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                         FastAPI                                  │
│                                                                  │
│   /repos    /benchmarks    /search    /jobs    /mcp/*           │
│                                         │                        │
│                            ┌────────────┴────────────┐          │
│                            ▼            ▼            ▼          │
│                       qdrant.py    symbols.py   treesitter.py   │
└─────────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
    ┌─────────┐         ┌──────────┐         ┌─────────┐
    │ Qdrant  │         │PostgreSQL│         │   Git   │
    │(vectors)│         │(symbols) │         │ (bare)  │
    └─────────┘         └──────────┘         └─────────┘
```

**No separate MCP server.** MCP endpoints live in FastAPI alongside existing routes.

### 11.3 PostgreSQL Schema (2 Tables Only)

```sql
-- Sandbox sessions for evaluation runs
CREATE TABLE sandboxes (
    id TEXT PRIMARY KEY,
    repo_id UUID REFERENCES repos(id) ON DELETE CASCADE NOT NULL,
    benchmark_id UUID REFERENCES benchmarks(id) ON DELETE CASCADE NOT NULL,
    commit_hash TEXT NOT NULL,
    cutoff_time TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL
);

-- Symbol definitions (extracted via tree-sitter at ingestion)
CREATE TABLE symbols (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    repo_id UUID REFERENCES repos(id) ON DELETE CASCADE NOT NULL,
    commit_hash TEXT NOT NULL,

    name TEXT NOT NULL,
    qualified_name TEXT NOT NULL,
    kind TEXT NOT NULL,  -- function, method, class, const

    file_path TEXT NOT NULL,
    start_line INT NOT NULL,
    end_line INT NOT NULL,

    signature TEXT,

    UNIQUE(repo_id, commit_hash, qualified_name)
);

CREATE INDEX idx_symbols_name ON symbols(repo_id, name);
CREATE INDEX idx_symbols_file ON symbols(repo_id, file_path);
```

**Not stored (computed on-demand via tree-sitter):**
- Call graph edges
- Import statements
- Scope analysis

### 11.4 MCP Tools (8 Total)

| Tool | Purpose |
|------|---------|
| `search` | Semantic search across code, issues, PRs |
| `read` | Read file content at commit |
| `list` | List directory contents |
| `log` | Git commit history (filtered by cutoff) |
| `diff` | Show commit changes |
| `symbol` | Symbol definition + call relationships (on-demand) |
| `outline` | File structure overview |
| `issue` | GitHub issue/PR details |

### 11.5 Tree-sitter Usage

| Use Case | When | Notes |
|----------|------|-------|
| Symbol extraction | Ingestion | Stored in PostgreSQL |
| Semantic chunking | Ingestion | Function/class-level chunks |
| Call graph | On-demand | Parsed when `symbol` tool called |
| Imports | On-demand | Parsed when `outline` tool called |
| File structure | On-demand | Parsed when `outline` tool called |

**Supported languages:** Python, JavaScript, TypeScript, Go, Rust, Java, C, C++, Ruby

### 11.6 Implementation Location

```
api/app/
├── routers/
│   └── mcp.py                 # NEW: /mcp/* endpoints
├── services/
│   ├── symbols.py             # NEW: Symbol table queries
│   └── treesitter.py          # NEW: On-demand AST parsing
└── mcp_tools/                 # NEW: Tool implementations
    ├── __init__.py
    ├── base.py                # Base class with cutoff enforcement
    ├── search.py              # search tool
    ├── files.py               # read, list, log, diff tools
    ├── code.py                # symbol, outline tools
    └── github.py              # issue tool
```

### 11.7 Ingestion Changes

Single new activity added to `OnboardRepoWorkflow`:

```python
# workers/activities/symbol_activities.py

@activity.defn
async def extract_symbols(repo_id: str, git_path: str, commit: str) -> dict:
    """Extract symbol definitions and store in PostgreSQL."""
    ...

# In workflow, after chunk_and_embed_code:
await workflow.execute_activity(
    extract_symbols,
    args=[repo_id, git_path, commit],
    start_to_close_timeout=timedelta(hours=1),
)
```

### 11.8 Context Building (Inlined)

Pre-fetch happens inside `setup_sandbox`, not as a separate activity:

```python
@activity.defn
async def setup_sandbox(benchmark_id: str, agent_config: dict) -> dict:
    benchmark = await get_benchmark(benchmark_id)

    # Create sandbox record in PostgreSQL
    sandbox_id = f"sandbox-{uuid4().hex[:12]}"
    await create_sandbox(sandbox_id, benchmark)

    # Build initial context inline (not separate activity)
    context = await build_initial_context(benchmark)

    return {
        "sandbox_id": sandbox_id,
        "initial_context": context,  # Goes into agent system prompt
    }
```

### 11.9 Phase 2 Deliverables (Updated)

1. MCP router in FastAPI (`/mcp/tools`, `/mcp/tools/{name}`)
2. PostgreSQL tables: `symbols`, `sandboxes`
3. Tree-sitter service for on-demand parsing
4. 8 MCP tools implementation
5. `extract_symbols` activity in ingestion pipeline

### 11.10 What We Explicitly Don't Build

| Skipped | Rationale |
|---------|-----------|
| Separate MCP container | FastAPI handles it |
| Redis | PostgreSQL sufficient for sandbox lookup |
| `call_edges` table | On-demand tree-sitter is fast enough |
| `imports` table | On-demand tree-sitter is fast enough |
| Separate context builder activity | Inlined into setup_sandbox |
| 15 tools | 8 tools cover 95% of use cases |
