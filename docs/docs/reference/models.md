# Models

Pydantic models for API request/response validation.

## Repository Models

::: app.models.repos
    options:
      show_root_heading: false
      members:
        - RepoCreate
        - RepoResponse
        - RepoListResponse

## Search Models

::: app.models.search
    options:
      show_root_heading: false
      members:
        - SearchRequest
        - SearchResponse
        - SearchResult
        - CodeRequest
        - CodeResponse

## Benchmark Models

::: app.models.benchmarks
    options:
      show_root_heading: false
      members:
        - BenchmarkCreate
        - BenchmarkResponse
        - BenchmarkListResponse
        - EvaluationRequest
        - EvaluationResponse

## Job Models

::: app.models.jobs
    options:
      show_root_heading: false
      members:
        - JobStatus
        - JobResponse
        - JobListResponse
