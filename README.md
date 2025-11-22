# ChronoForge

> Time-travel-capable knowledge lake for AI coding agents

ChronoForge is a self-hosted platform that enables automatic bug triage by placing AI agents in historical bug contexts—before fixes were applied. It ingests your codebase, GitHub issues, and PRs, then provides a "time machine" API that returns only information available at any given point in history.

## Two Modes

| Mode | Use Case | Services | Command |
|------|----------|----------|---------|
| **Dev Assistant** | Power up your LLM with MCP tools for a repo you're working on | 4 containers | `make dev-assist` |
| **Full Stack** | Complete evaluation platform with Temporal workflows | 11 containers | `make dev` |

## Quick Start: Dev Assistant Mode

The fastest way to supercharge your AI coding assistant:

```bash
# First-time setup
make setup

# Start lightweight stack (API + Postgres + Qdrant + TEI)
make dev-assist

# Add your repository
chronoforge repos add https://github.com/owner/repo

# Watch indexing progress
chronoforge repos show <id> --watch

# Get MCP config for your client
chronoforge config mcp --client claude-desktop --repo owner/repo
```

After indexing, your LLM has access to 8 powerful tools:
- `search` - Semantic search across code, issues, PRs
- `read` - Read file content with line numbers
- `list` - Browse directory structure
- `symbol` - Find definitions + call relationships
- `outline` - File structure overview
- `log` / `diff` - Git history exploration
- `issue` - GitHub issue/PR details

### Dev Assistant Services

| Service | URL | Description |
|---------|-----|-------------|
| **API** | http://localhost:8001 | REST + MCP API |
| **API Docs** | http://localhost:8001/docs | Interactive Swagger docs |
| **Qdrant** | http://localhost:6333/dashboard | Vector DB admin |

## Quick Start: Full Stack Mode

For the complete evaluation platform with workflow orchestration:

```bash
# First-time setup
make setup

# Start everything (11 services)
make dev
```

### Full Stack Services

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
# === Dev Assistant Mode (Lightweight) ===
make dev-assist         # Start 4-container stack
make dev-assist-down    # Stop dev assistant
make dev-assist-logs    # View logs
make dev-assist-status  # Container status
make dev-assist-rebuild # Rebuild API image

# === Full Stack Mode ===
make dev          # Start everything (11 services)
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
│   ├── docker-compose.yml           # Full stack (11 services)
│   ├── docker-compose.dev.yml       # Dev assistant mode (4 services)
│   ├── docker-compose.override.yml  # Dev-specific overrides
│   └── configs/                     # Service configs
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

Install the CLI for repository management and MCP configuration:

```bash
make install-cli
# or: pip install -e ./cli
```

### Repository Management

```bash
chronoforge repos list              # List all repos with status
chronoforge repos add <github-url>  # Add and index a repo
chronoforge repos show <id>         # Show repo details
chronoforge repos show <id> -w      # Watch indexing progress
chronoforge repos sync <id>         # Re-index (dev-assist mode)
chronoforge repos delete <id>       # Remove a repo
```

### Configuration

```bash
chronoforge config init             # Interactive quickstart wizard
chronoforge config show             # Show current settings
chronoforge config env              # Output example .env file
chronoforge config mcp              # MCP config (auto-detects repos)
```

### MCP Client Configuration

Generate config for your MCP client:

```bash
# For Claude Desktop
chronoforge config mcp --client claude-desktop --repo owner/repo

# For Cursor
chronoforge config mcp --client cursor --repo owner/repo

# Raw HTTP endpoints
chronoforge config mcp --client http --repo owner/repo
```

### MCP Stdio Server

For clients that use stdio transport (Claude Desktop, Cursor):

```bash
chronoforge mcp-serve --repo owner/repo
```

This bridges the MCP protocol to the ChronoForge HTTP API. Example Claude Desktop config:

```json
{
  "mcpServers": {
    "chronoforge": {
      "command": "chronoforge",
      "args": ["mcp-serve", "--repo", "owner/repo"]
    }
  }
}
```

### Other Commands

```bash
chronoforge status                  # Check API health
chronoforge search "query"          # Search across repos
chronoforge --help                  # Full command list
```

## Requirements

### Dev Assistant Mode
- Docker with Compose v2
- NVIDIA GPU with CUDA (for TEI embeddings) OR use a remote embedding service
- ~8GB RAM recommended

### Full Stack Mode
- Everything above, plus:
- ~16GB RAM recommended (more services)

> **Note:** If you don't have a GPU, you can comment out the `tei` service in `docker-compose.dev.yml` and configure a remote embedding endpoint in your `.env`.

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
