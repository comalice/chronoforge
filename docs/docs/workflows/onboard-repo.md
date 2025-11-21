# OnboardRepoWorkflow

The `OnboardRepoWorkflow` handles initial repository ingestion—from clone to fully indexed vectors.

## Trigger

- **API**: `POST /repos` with GitHub URL
- **CLI**: `chronoforge repos add <url>`

## Workflow Steps

```mermaid
sequenceDiagram
    participant W as Workflow
    participant G as Git
    participant GH as GitHub API
    participant L as LakeFS
    participant Q as Qdrant
    participant T as TEI

    W->>G: clone_repository
    W->>G: detect_default_branch
    W->>L: create_lakefs_repo
    W->>Q: create_qdrant_collection
    W->>G: get_file_tree
    loop For each file
        W->>G: get_file_content
        W->>W: chunk_code (Tree-sitter)
        W->>T: generate_embeddings
    end
    W->>Q: batch_upsert_vectors
    W->>GH: fetch_issues
    W->>GH: fetch_pull_requests
    loop For each issue/PR
        W->>T: generate_embeddings
        W->>Q: upsert_vectors
    end
    W->>L: create_snapshot_branch
    W->>W: update_repo_metadata
```

## Activities

### `clone_repository`
Clones the repository as a bare repo to `/git-cache/{repo_id}`.

```python
::: workers.activities.git_activities.clone_repository
```

### `detect_default_branch`
Determines `main` vs `master` or other default branch.

### `create_lakefs_repo`
Creates a LakeFS repository: `{owner}-{name}`.

### `create_qdrant_collection`
Creates Qdrant collection: `{owner}_{name}_context` with payload indexes.

### `chunk_code`
Uses Tree-sitter to parse source files into AST-aware chunks:

- Functions and methods as individual chunks
- Classes split by methods
- Large files chunked with overlap

### `generate_embeddings`
Calls TEI with NV-Embed-v2:

- Batches up to 32 texts
- Uses `passage:` prefix for documents
- Returns 4096-dim vectors

### `fetch_issues` / `fetch_pull_requests`
GitHub GraphQL API to retrieve:

- Issue/PR body and comments
- Author and timestamp (`created_at`)
- Labels and state

### `batch_upsert_vectors`
Bulk upsert to Qdrant with payload:

```json
{
  "chunk_hash": "sha256...",
  "source_type": "code",
  "occurred_at": "2024-01-15T10:00:00Z",
  "content": "..."
}
```

### `create_snapshot_branch`
Creates immutable LakeFS branch: `context/ingest-{date}--{run_id}`.

## Error Handling

| Error | Handling |
|-------|----------|
| Clone fails (private repo) | Fail workflow, check GitHub token |
| Rate limited | Automatic retry with exponential backoff |
| TEI unavailable | Retry with 30s delay |
| Qdrant connection | Retry up to 5 times |

## Duration

- Small repo (<1k files): ~5-10 minutes
- Medium repo (1k-10k files): ~30-60 minutes
- Large repo (10k+ files): 1-3 hours

Monitor progress in Temporal UI.
