# CLI Reference

The ChronoForge CLI provides command-line access to common operations.

## Installation

The CLI is installed with the project:

```bash
make install-cli
```

Or directly:

```bash
cd cli && poetry install
```

## Usage

```bash
# Via make
make cli ARGS="<command>"

# Directly
cd cli && python -m chronoforge_cli.main <command>
```

## Commands

### `status`

Check API connectivity.

```bash
make cli-status
# or
chronoforge status
```

### `repos`

Repository management.

```bash
# List all repositories
chronoforge repos list

# Add a repository
chronoforge repos add https://github.com/owner/repo

# Get repository details
chronoforge repos get <repo-id>

# Delete a repository
chronoforge repos delete <repo-id>
```

### `benchmarks`

Benchmark management.

```bash
# List benchmarks
chronoforge benchmarks list

# List benchmarks for a repo
chronoforge benchmarks list --repo-id <uuid>

# Get benchmark details
chronoforge benchmarks get <benchmark-id>

# Export benchmarks to JSON
chronoforge benchmarks export --output benchmarks.json
```

### `jobs`

Workflow job status.

```bash
# List recent jobs
chronoforge jobs list

# Get job details
chronoforge jobs get <job-id>

# Wait for job completion
chronoforge jobs wait <job-id>
```

### `search`

Time-machine search.

```bash
# Search with cutoff date
chronoforge search "authentication bug" \
  --repo-id <uuid> \
  --cutoff "2024-03-15T00:00:00Z"

# Search current (no cutoff)
chronoforge search "how to configure logging" --repo-id <uuid>
```

## Configuration

The CLI reads from environment variables or `.env`:

```bash
# API endpoint
CHRONOFORGE_API_URL=http://localhost:8001

# Optional: API key (if authentication enabled)
CHRONOFORGE_API_KEY=xxx
```

## Output Formats

Most commands support output formatting:

```bash
# JSON output
chronoforge repos list --format json

# Table output (default)
chronoforge repos list --format table

# Quiet (IDs only)
chronoforge repos list --format quiet
```

## Module Reference

::: chronoforge_cli.main
    options:
      show_root_heading: false

::: chronoforge_cli.commands.repos
    options:
      show_root_heading: false

::: chronoforge_cli.commands.benchmarks
    options:
      show_root_heading: false

::: chronoforge_cli.commands.jobs
    options:
      show_root_heading: false

::: chronoforge_cli.commands.search
    options:
      show_root_heading: false
