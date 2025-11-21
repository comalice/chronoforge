# Routers

FastAPI route handlers for the ChronoForge API.

## repos

Repository management endpoints.

::: app.routers.repos
    options:
      show_root_heading: false
      members:
        - list_repos
        - get_repo
        - create_repo
        - delete_repo

## search

Time-machine search endpoints.

::: app.routers.search
    options:
      show_root_heading: false
      members:
        - search_context
        - get_code_at_commit

## benchmarks

Benchmark management and evaluation endpoints.

::: app.routers.benchmarks
    options:
      show_root_heading: false
      members:
        - list_benchmarks
        - get_benchmark
        - create_benchmark
        - evaluate_benchmark

## jobs

Workflow job status endpoints.

::: app.routers.jobs
    options:
      show_root_heading: false
      members:
        - list_jobs
        - get_job

## health

Health check endpoints.

::: app.routers.health
    options:
      show_root_heading: false
