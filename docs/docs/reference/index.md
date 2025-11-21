# API Reference

Auto-generated documentation from Python docstrings.

## Modules

### FastAPI Application

- [Routers](routers.md) - API endpoint handlers
- [Models](models.md) - Pydantic request/response models
- [Services](services.md) - Business logic and integrations

### Temporal Workers

- [Activities](../workers/activities.md) - Individual task implementations

## OpenAPI Documentation

The FastAPI application auto-generates interactive API documentation:

- **Swagger UI**: [http://localhost:8001/docs](http://localhost:8001/docs)
- **ReDoc**: [http://localhost:8001/redoc](http://localhost:8001/redoc)
- **OpenAPI JSON**: [http://localhost:8001/openapi.json](http://localhost:8001/openapi.json)

## Quick Links

### Repositories

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/repos` | GET | List all repositories |
| `/repos` | POST | Add and onboard a repository |
| `/repos/{id}` | GET | Get repository details |
| `/repos/{id}` | DELETE | Remove a repository |

### Search

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/search` | GET | Time-machine vector search |
| `/search/code` | POST | Get code at specific commit |

### Benchmarks

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/benchmarks` | GET | List benchmarks |
| `/benchmarks/{id}` | GET | Get benchmark details |
| `/benchmarks/{id}/evaluate` | POST | Run agent evaluation |

### Jobs

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/jobs` | GET | List workflow jobs |
| `/jobs/{id}` | GET | Get job status |

### Health

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health/ready` | GET | Readiness check |
| `/health/live` | GET | Liveness check |
