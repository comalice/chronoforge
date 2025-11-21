# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

ChronoForge is a self-hosted platform for AI agent evaluation that creates a "time machine" API - returning only information available at any historical point. It ingests GitHub repositories, issues, and PRs into timestamp-indexed vectors, enabling agents to debug bugs using only knowledge available before fixes were applied.

## Development Commands

```bash
make setup          # First-time: check prereqs, create .env
make install        # Install Python (Poetry) + npm dependencies
make dev            # Start entire dev environment (11 Docker services)
make down           # Stop all services
make health         # Verify all services are healthy

make test           # Run all tests (API + workers + CLI)
make test-api       # API tests only
make test-workers   # Worker tests only
make lint           # Ruff linter
make format         # Ruff formatter
make typecheck      # mypy type checking

make docs           # Serve documentation at localhost:8000
make docs-build     # Build static HTML to docs/site/

make logs           # Follow all container logs
make logs-api       # API logs only
make shell-api      # Bash into API container
make db-shell       # PostgreSQL psql client
```

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌──────────────────┐
│  React/Vite │────▶│  FastAPI    │────▶│  Temporal.io     │
│  :3000      │     │  :8001      │     │  Workflows       │
└─────────────┘     └─────────────┘     └──────────────────┘
                           │                     │
        ┌──────────────────┼─────────────────────┘
        ▼                  ▼                  ▼
┌───────────────┐  ┌───────────────┐  ┌───────────────┐
│  PostgreSQL   │  │    Qdrant     │  │ LakeFS+MinIO  │
│  Metadata     │  │  Vectors      │  │ Object Store  │
└───────────────┘  └───────────────┘  └───────────────┘
```

**Key Components:**
- `api/` - FastAPI backend with async SQLAlchemy, routes in `routers/`, business logic in `services/`
- `workers/` - Temporal.io workers with `workflows/` (orchestration) and `activities/` (individual tasks)
- `web/` - React + Vite + Tailwind frontend, pages in `app/`, shared UI in `components/`
- `cli/` - Click-based CLI with commands in `commands/` subdir
- `docker/` - Docker Compose files and service configs

**Core Temporal Workflows:**
- `OnboardRepoWorkflow` - Clone repo → create collections → chunk code → ingest issues/PRs → embed vectors
- `ExtractBenchmarksWorkflow` - Find fix commits, validate with FAIL→PASS test pattern
- `EvaluateAgentWorkflow` - Run agent in sandbox at historical point, compare patch to known fix

## Technology Stack

| Layer | Tech |
|-------|------|
| API | FastAPI, SQLAlchemy 2.0 (async), Pydantic |
| Workers | Temporal.io, Tree-sitter (code parsing) |
| Frontend | React 18, Vite, TypeScript, Tailwind CSS |
| CLI | Click, Rich |
| Database | PostgreSQL 16 |
| Vectors | Qdrant (timestamp-filtered) |
| Storage | LakeFS + MinIO (S3-compatible) |
| Embeddings | TEI + NV-Embed-v2 |

## Code Conventions

- Python: strict mypy typing, async/await everywhere, Ruff for linting/formatting
- 100 char line limit
- All API operations async with asyncpg driver
- Pydantic models for all request/response validation
- Temporal activities are individual I/O units; workflows orchestrate

## Service Ports (Development)

| Service | Port | UI URL |
|---------|------|--------|
| Frontend | 3000 | http://localhost:3000 |
| API | 8001 | http://localhost:8001/docs |
| Documentation | 8000 | http://localhost:8000 (via `make docs`) |
| Temporal UI | 8080 | http://localhost:8080 |
| Qdrant | 6333 | http://localhost:6333/dashboard |
| LakeFS | 8000 | http://localhost:8000 |
| MinIO | 9001 | http://localhost:9001 |

## Critical Design Patterns

1. **Time Machine:** All Qdrant payloads have `occurred_at` timestamp. Queries filter with `occurred_at < cutoff_date` to return only historical knowledge.

2. **Deterministic Replay:** Ingestion is deterministic. Same input → same output for reproducible benchmarks.

3. **No External APIs:** TEI/vLLM run locally. Zero calls to Anthropic, OpenAI, or HuggingFace endpoints.

4. **Bare Git Repos:** Stored in LakeFS/MinIO as bare repos. Historical file retrieval via `git show <ref>:<path>`.

5. **Two Worker Types:** `ingestion` (CPU-light, data collection) and `eval` (GPU + Docker socket for sandboxed agent runs).

## Environment Setup

Required in `.env` (copy from `.env.example`):
```bash
GITHUB_TOKEN=ghp_xxxx  # repo scope, from github.com/settings/tokens
```

Other variables have working defaults for Docker development.
