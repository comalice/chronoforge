# Project: ChronoForge  
**A Self-Hosted, Open-Source, Time-Travel-Capable Knowledge Lake for AI Coding Agents**  
**Date: November 20, 2025**

## 1. Mission
Build a fully self-hosted system that, given a GitHub repository URL, ingests all relevant knowledge (code, documentation, issues, PRs, and community chatter) in such a way that an AI agent can be placed exactly in the past — before a bug was fixed — and be forced to solve it using only information that existed at that moment, with zero future leakage. The system must also automatically discover and catalog real historical bugs as reproducible evaluation benchmarks.

## 2. Core Principles
- Everything is immutable and versioned like Git.
- No managed cloud services, no recurring API costs.
- Deterministic ingestion and replay (bit-for-bit reproducible runs).
- Code is state-based (use Git itself for history); context is event-based (timestamp-filtered).
- Operate at ~$150–250/month hardware cost.

## 3. High-Level Architecture

```
┌─────────────────┐
│   Web Frontend  │  React + Tailwind (simple form + job dashboard)
└──────┬──────────┘
       │
┌──────▼───────────┐
│     FastAPI      │  REST + WebSocket for job status
└──────┬───────────┘
       │
┌──────▼───────────┐
│   Temporal.io    │  Durable orchestration (self-hosted cluster)
└──────┬──────┬────┘
       │      │
  Ingestion   Replay & Eval Workflows
       │      │
   ┌───▼────┐ │
   │ Workers│ │
   └────┬───┘ │
        │     │
   ┌────▼─────▼─────────────────────────┐
   │  Data Plane                        │
   │                                    │
   │  LakeFS ↔ MinIO (S3)               │  Versioned data lake
   │  Qdrant (vector DB)                │  Timestamp-filtered search
   │  PostgreSQL                        │  Metadata, timelines, benchmarks
   │  Git (local bare repos)            │  Historical code retrieval
   └────────────────────────────────────┘
```

## 4. Primary Data Flows

### 4.1 Repository Onboarding (One-Time per Repo)
User submits GitHub URL → Temporal starts `OnboardRepoWorkflow`:
1. Shallow clone + convert to bare repo (stored in MinIO via LakeFS).
2. Full ingestion run on current HEAD (creates first LakeFS commit).
3. Schedule recurring incremental runs (daily/weekly).

### 4.2 Full Ingestion Run (Temporal Workflow)
Creates a new immutable LakeFS commit containing:

| Source                  | Method                                 | Storage & Indexing |
|-------------------------|----------------------------------------|--------------------|
| Code (latest only)      | Sparse checkout + Tree-sitter          | Chunks → Qdrant (HEAD only) |
| Historical commits      | None (retrieved on-demand via `git show`) | — |
| GitHub Issues/PRs/Discussions | GraphQL bulk export                  | Raw JSONL in LakeFS, embedded + timestamp → Qdrant |
| Documentation           | Crawl README, docs/, sitemap           | Markdown → Unstructured.io → chunks → Qdrant |
| Discord                 | User-provided export zip or bot        | Raw → Llama 3.1 summarizer → summary + raw link → Qdrant |
| StackOverflow / Reddit / HN | Monthly bulk dumps + incremental API | Same as Discord |
| All events              | Enforce `occurred_at` timestamp       | Required payload in Qdrant |

Every chunk gets a deterministic `sha256(content + metadata)` ID and a manifest.json recording exact tool/model versions.

### 4.3 Automatic Benchmark Discovery (Nightly Temporal Workflow)
`ExtractBenchmarksWorkflow`:
- Walk git history looking for commits containing “fix”, “resolve”, “close”, etc.
- For each candidate:
  - Checkout parent → run tests → record FAIL
  - Checkout fix commit → run tests → record PASS
  - If FAIL → PASS and at least one test file changed → register as benchmark
- Store in PostgreSQL `benchmarks` table with `pre_fix_commit`, `fix_commit`, `merged_at`, linked issue, test command.

## 5. Replay / Evaluation Mode

Given a benchmark ID:
1. Temporal starts `EvaluateAgentWorkflow(benchmark_id, agent_version)`
2. Spin up isolated sandbox container with repo checked out to `pre_fix_commit`
3. All retrieval calls are intercepted by the Time Machine:
   - Code requests → `git show pre_fix_commit:path/to/file.py`
   - Context search → Qdrant query with filter `occurred_at < merged_at`
   - Optional: Neo4j graph traversal for symbol/issue links (phase-2 feature)
4. Agent runs with temperature=0 and frozen model versions
5. Agent submits patch → compute edit similarity / exact match vs. real fix
6. Store results + full replay artifacts in new LakeFS branch (reproducible forever)

## 6. Core Database Schemas (PostgreSQL)

```sql
repos (id, url, default_branch, last_ingested_commit)
ingestion_runs (id, repo_id, lakefs_commit, started_at, completed_at, manifest_json)
context_events (
    id UUID,
    repo_id UUID,
    source_type TEXT,           -- github_issue, discord_message, etc.
    source_id TEXT,
    occurred_at TIMESTAMPTZ,    -- REAL-WORLD timestamp (critical)
    ingested_at TIMESTAMPTZ,
    lakefs_path TEXT,
    chunk_hash TEXT,
    payload JSONB
)
benchmarks (
    id UUID,
    repo_id UUID,
    pre_fix_commit TEXT,
    fix_commit TEXT,
    merged_at TIMESTAMPTZ,
    issue_url TEXT,
    test_command TEXT,
    status TEXT DEFAULT 'active'
)
evaluation_runs (
    id UUID,
    benchmark_id UUID,
    agent_version TEXT,
    succeeded BOOLEAN,
    patch_similarity FLOAT,
    lakefs_replay_branch TEXT,
    started_at, completed_at
)
```

## 7. Technology Stack (Final 2025 Choices)

| Layer                | Technology                          | Rationale |
|----------------------|-------------------------------------|-----------|
| Orchestration        | Temporal.io (self-hosted)           | Durable, replayable workflows |
| Data Lake            | LakeFS + MinIO                      | Git semantics over any data |
| Vector Search        | Qdrant                              | Best open-source timestamp filtering |
| Embeddings           | NV-Embed or Qwen3-Embedding (vLLM/TEI) | Current MTEB leaders |
| Code Parsing         | Tree-sitter                         | AST-aware chunking |
| Document Cleaning    | Unstructured.io                     | Best noisy → clean markdown |
| Summarization        | Llama 3.1 8B/70B via Ollama/vLLM    | Local, cheap |
| Graph (optional)     | Neo4j                               | Symbol/issue linking |
| Metadata             | PostgreSQL                          | Relational timelines |
| API / Frontend       | FastAPI + React                     | Modern, simple |

## 8. Cost & Scale Targets
- Base server: Hetzner AX41 or equivalent (~$150/mo) + optional RTX 4090 ($2,000 one-time)
- 100 medium repos or 10 monorepos comfortably
- Incremental ingestion < 1 hour per repo
- Replay sandbox startup < 15 seconds

## 9. Deliverables & Phases

| Phase | Goal | Duration |
|-------|------|----------|
| 1     | Temporal + LakeFS + MinIO + basic GitHub code/issue ingestion | 2 weeks |
| 2     | Qdrant + NV-Embed + timestamp filtering + replay harness | 2 weeks |
| 3     | Benchmark extractor + first 100 auto-benchmarks | 1 week |
| 4     | Community ingestion (bulk + Discord) + summarization | 2 weeks |
| 5     | Optional Neo4j graph + agent evaluation dashboard | 2 weeks |

ChronoForge is complete when an AI agent can be dropped into any historical bug across hundreds of repositories and be rigorously, reproducibly, and fairly evaluated — entirely on your own hardware, forever.
