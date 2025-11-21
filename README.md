# ChronoForge

> Time-travel-capable knowledge lake for AI coding agents

ChronoForge is a self-hosted platform that enables automatic bug triage by placing AI agents in historical bug contexts—before fixes were applied. It ingests your codebase, GitHub issues, and PRs, then provides a "time machine" API that returns only information available at any given point in history.

## Quick Start

```bash
# First-time setup
make setup

# Start everything
make dev
```

That's it. The entire development environment spins up with a single command.

## What You Get

After `make dev`, these services are available:

| Service | URL | Description |
|---------|-----|-------------|
| **Web UI** | http://localhost:3000 | Main dashboard |
| **API** | http://localhost:8001 | REST API |
| **API Docs** | http://localhost:8001/docs | Interactive Swagger docs |
| **Temporal UI** | http://localhost:8080 | Workflow monitoring |
| **MinIO Console** | http://localhost:9001 | Object storage admin |
| **LakeFS** | http://localhost:8000 | Data lake versioning |
| **Qdrant Dashboard** | http://localhost:6333/dashboard | Vector DB admin |

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              ChronoForge                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ┌─────────┐     ┌─────────┐     ┌──────────────┐     ┌─────────────────┐   │
│  │ Web UI  │────▶│   API   │────▶│   Temporal   │────▶│    Workers      │   │
│  │ :3000   │     │  :8001  │     │    :7233     │     │ (ingestion/eval)│   │
│  └─────────┘     └─────────┘     └──────────────┘     └─────────────────┘   │
│                        │                                       │             │
│                        ▼                                       ▼             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                         Storage Layer                                │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │    │
│  │  │PostgreSQL│  │  Qdrant  │  │  LakeFS  │  │  MinIO   │            │    │
│  │  │  :5432   │  │  :6333   │  │  :8000   │  │  :9000   │            │    │
│  │  │ metadata │  │ vectors  │  │ versions │  │ objects  │            │    │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                               │
│  ┌──────────────────┐                                                        │
│  │ TEI (Embeddings) │  NV-Embed-v2 for semantic search                      │
│  │      :8081       │                                                        │
│  └──────────────────┘                                                        │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Development Commands

```bash
# === Lifecycle ===
make dev          # Start everything
make down         # Stop everything
make restart      # Restart all services
make status       # Show container status
make health       # Check service health

# === Logs ===
make logs         # All logs (follow mode)
make logs-api     # API logs only
make logs-workers # Worker logs
make logs-web     # Frontend logs

# === Building ===
make build        # Build all images
make rebuild      # Rebuild from scratch (no cache)

# === Shell Access ===
make shell-api    # Shell into API container
make shell-worker # Shell into worker container
make shell-web    # Shell into web container
make db-shell     # PostgreSQL shell

# === Testing & Quality ===
make test         # Run all tests
make lint         # Run linters
make format       # Format code
make typecheck    # Type checking

# === Documentation ===
make docs         # Serve docs at localhost:8000
make docs-build   # Build static HTML

# === Local Development ===
make install      # Install all deps locally (for IDE support)
make install-api  # Install API deps
make install-cli  # Install CLI

# === Cleanup ===
make clean        # Remove temp files and caches
make reset        # Delete all data (keeps images)
make nuke         # Remove everything (nuclear option)
```

## Project Structure

```
.
├── api/                 # FastAPI backend
│   ├── app/
│   │   ├── routers/     # API endpoints
│   │   ├── services/    # Business logic
│   │   └── main.py      # App entry
│   └── Dockerfile
│
├── workers/             # Temporal workers
│   ├── workflows/       # Durable workflows
│   ├── activities/      # Individual tasks
│   └── Dockerfile
│
├── web/                 # React + Vite frontend
│   ├── src/
│   │   ├── app/         # Routes
│   │   └── components/  # UI components
│   └── Dockerfile.dev
│
├── cli/                 # Command-line interface
│   └── chronoforge_cli/
│
├── docker/
│   ├── docker-compose.yml
│   ├── docker-compose.override.yml  # Dev-specific config
│   └── configs/         # Service configs
│
├── scripts/
│   ├── dev-setup.sh     # First-time setup
│   └── health-check.sh  # Service health checker
│
├── Makefile             # All dev commands
└── .env.example         # Environment template
```

## Configuration

Copy `.env.example` to `.env` and configure:

```bash
# Required for GitHub ingestion
GITHUB_TOKEN=your_github_personal_access_token

# Everything else has sensible defaults for local development
```

### GitHub Token

To ingest issues and PRs from GitHub:

1. Go to https://github.com/settings/tokens
2. Generate a new token with `repo` scope (or `public_repo` for public repos only)
3. Add to `.env`: `GITHUB_TOKEN=ghp_xxxxx`

## First-Time LakeFS Setup

On first run, LakeFS requires initial setup:

1. Open http://localhost:8000
2. Create an admin user (credentials shown on screen)
3. Note the access key and secret
4. Update `.env` with the new credentials (optional—defaults work for local dev)

## CLI Usage

The ChronoForge CLI provides quick access to common operations:

```bash
# Check system status
make cli-status

# List repositories
make cli-repos

# Or use directly
cd cli && python -m chronoforge_cli.main --help
```

## Troubleshooting

### Services not starting?

```bash
# Check what's happening
make health
make logs

# Nuclear reset
make reset  # Deletes data, keeps images
make dev    # Restart fresh
```

### Port conflicts?

If you have services already running on the default ports, you can modify the port mappings in `docker/docker-compose.yml`.

### WSL2/Docker Desktop issues?

The `docker-compose.override.yml` enables polling for file watchers, which works better in WSL2. If you still have issues with hot reload, try restarting Docker Desktop.

## Tech Stack

| Layer | Technology |
|-------|------------|
| Orchestration | Temporal.io |
| Vector Search | Qdrant |
| Data Lake | LakeFS + MinIO |
| Database | PostgreSQL |
| Embeddings | TEI + NV-Embed-v2 |
| API | FastAPI |
| Frontend | React + Vite + Tailwind |
| CLI | Click |

## License

MIT
