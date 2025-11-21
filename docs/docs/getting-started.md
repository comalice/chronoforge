# Getting Started

This guide walks you through setting up ChronoForge for local development.

## Prerequisites

- **Docker** with Docker Compose V2
- **Python 3.11+** with Poetry
- **Node.js 18+** with npm
- **Git**
- **~16GB RAM** minimum (32GB recommended for full stack)

## Installation

### 1. Clone and Setup

```bash
git clone https://github.com/your-org/chronoforge.git
cd chronoforge

# First-time setup (creates .env, checks prerequisites)
make setup
```

### 2. Configure Environment

Edit `.env` with your settings:

```bash
# Required: GitHub token for issue/PR ingestion
GITHUB_TOKEN=ghp_your_token_here
```

Get a GitHub token at [github.com/settings/tokens](https://github.com/settings/tokens) with `repo` scope.

### 3. Install Dependencies

```bash
# Install Python (Poetry) and Node dependencies
make install
```

### 4. Start Services

```bash
# Start all 11 Docker services
make dev
```

Wait ~30-60 seconds for all services to initialize, then verify:

```bash
make health
```

## Service URLs

Once running, these services are available:

| Service | URL | Purpose |
|---------|-----|---------|
| Web UI | http://localhost:3000 | Main dashboard |
| API | http://localhost:8001 | REST API |
| API Docs | http://localhost:8001/docs | Swagger/OpenAPI |
| Temporal UI | http://localhost:8080 | Workflow monitoring |
| Qdrant | http://localhost:6333/dashboard | Vector DB admin |
| LakeFS | http://localhost:8000 | Data lake versioning |
| MinIO | http://localhost:9001 | Object storage admin |

## Your First Repository

### Via Web UI

1. Open http://localhost:3000
2. Click "Add Repository"
3. Enter a GitHub URL (e.g., `https://github.com/langchain-ai/langchain`)
4. Click "Onboard"
5. Monitor progress in Temporal UI (http://localhost:8080)

### Via CLI

```bash
# Add a repository
make cli ARGS="repos add https://github.com/owner/repo"

# List repositories
make cli-repos

# Check job status
make cli ARGS="jobs list"
```

### Via API

```bash
curl -X POST http://localhost:8001/repos \
  -H "Content-Type: application/json" \
  -d '{"url": "https://github.com/owner/repo"}'
```

## Time Machine Query

Once a repository is ingested, query it with a time cutoff:

```bash
# Search for code context as of a specific date
curl "http://localhost:8001/search?repo_id=<uuid>&q=authentication&cutoff=2023-06-15T00:00:00Z"
```

The API returns only information that existed before the cutoff date.

## Development Workflow

### Running Tests

```bash
make test           # All tests
make test-api       # API tests only
make test-workers   # Worker tests only
```

### Code Quality

```bash
make lint           # Run Ruff linter
make format         # Auto-format code
make typecheck      # Run mypy
```

### Viewing Logs

```bash
make logs           # All services
make logs-api       # API only
make logs-workers   # Workers only
```

### Shell Access

```bash
make shell-api      # Bash into API container
make shell-worker   # Bash into worker container
make db-shell       # PostgreSQL psql
```

## Stopping Services

```bash
make down           # Stop all containers
make reset          # Stop and delete all data (keeps images)
make nuke           # Remove everything including images
```

## Troubleshooting

### Services won't start

```bash
make health         # Check detailed status
make logs           # Watch startup logs
```

### Port conflicts

Edit port mappings in `docker/docker-compose.yml`.

### Database issues

```bash
make reset          # Delete volumes, restart fresh
make dev
```

### Hot reload not working (WSL2)

The `docker-compose.override.yml` enables polling. Try:

```bash
make restart
```

## Next Steps

- Read the [Architecture](architecture.md) guide for system design details
- Explore [Workflows](workflows/index.md) to understand ingestion and evaluation
- Check the [API Reference](reference/index.md) for endpoint documentation
