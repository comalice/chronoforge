# ExtractBenchmarksWorkflow

The `ExtractBenchmarksWorkflow` automatically discovers fix commits and validates them as reproducible benchmarks.

## Trigger

- **Scheduled**: Nightly for active repositories
- **Manual**: Via API or Temporal UI

## Benchmark Criteria

A valid benchmark requires:

1. **Fix commit** with message containing: `fix`, `resolve`, `bug`, `issue`, `closes #`, `fixes #`
2. **Test file changes** - At least one test file modified
3. **Source file changes** - At least one non-test file modified
4. **FAIL→PASS pattern** - Tests fail before fix, pass after

## Workflow Steps

```mermaid
flowchart TD
    A[Start] --> B[Search git log for fix commits]
    B --> C{For each candidate}
    C --> D[Checkout pre-fix commit]
    D --> E[Run test command]
    E --> F{Tests fail?}
    F -->|No| C
    F -->|Yes| G[Checkout fix commit]
    G --> H[Run test command]
    H --> I{Tests pass?}
    I -->|No| C
    I -->|Yes| J[Register benchmark]
    J --> C
    C -->|Done| K[Save to PostgreSQL]
```

## Activities

### `search_fix_commits`
Searches git history:

```bash
git log --grep="fix\|resolve\|bug" -i --no-merges --format="%H %s"
```

### `parse_commit_metadata`
Extracts:

- Changed files (test vs source)
- Linked issue numbers (`fixes #123`)
- Author date (used as `merged_at`)

### `validate_fail_pass`
Runs test command at both commits:

```python
# At pre_fix_commit (parent of fix)
result_before = run_tests()  # Expect FAIL

# At fix_commit
result_after = run_tests()   # Expect PASS

if result_before.failed and result_after.passed:
    return BenchmarkValid(...)
```

### `register_benchmark`
Inserts into PostgreSQL:

```sql
INSERT INTO benchmarks (
    repo_id,
    pre_fix_commit,
    fix_commit,
    merged_at,
    test_command,
    test_files_changed,
    src_files_changed
) VALUES (...);
```

## Test Command Detection

The workflow auto-detects test commands:

| File | Command |
|------|---------|
| `pytest.ini` / `pyproject.toml` | `pytest` |
| `package.json` with test script | `npm test` |
| `Cargo.toml` | `cargo test` |
| `go.mod` | `go test ./...` |

Override with `test_command` in benchmark metadata.

## Difficulty Scoring

Benchmarks are auto-scored:

| Difficulty | Criteria |
|------------|----------|
| **Easy** | 1-2 files changed, <50 lines |
| **Medium** | 3-5 files, 50-200 lines |
| **Hard** | 6+ files or >200 lines |

## Output

Each benchmark contains:

```json
{
  "id": "uuid",
  "repo_id": "uuid",
  "pre_fix_commit": "abc123^",
  "fix_commit": "abc123",
  "merged_at": "2024-03-15T10:00:00Z",
  "issue_url": "https://github.com/owner/repo/issues/42",
  "test_command": "pytest tests/test_auth.py",
  "test_files_changed": ["tests/test_auth.py"],
  "src_files_changed": ["src/auth/handler.py"],
  "difficulty": "medium"
}
```
