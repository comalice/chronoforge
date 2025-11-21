# EvaluateAgentWorkflow

The `EvaluateAgentWorkflow` runs AI agents against historical bugs in isolated sandboxes.

## Trigger

- **API**: `POST /benchmarks/{id}/evaluate`
- **CLI**: `chronoforge benchmarks evaluate <id>`

## Concept

The agent is placed in a "time machine":

1. Repository checked out at `pre_fix_commit` (the buggy state)
2. Only knowledge available before `merged_at` is accessible
3. Agent attempts to fix the bug using time-machine tools
4. Output patch is compared to the known `fix_commit`

## Workflow Steps

```mermaid
sequenceDiagram
    participant W as Workflow
    participant D as Docker
    participant A as Agent
    participant API as Time Machine API
    participant Q as Qdrant

    W->>D: Create sandbox container
    W->>D: Mount repo @ pre_fix_commit
    W->>D: Inject time machine tools
    D->>A: Start agent loop
    A->>API: Search with cutoff
    API->>Q: Filter occurred_at < cutoff
    Q->>API: Historical results only
    API->>A: Context
    A->>A: Generate patch
    A->>D: Write patch file
    D->>W: Patch output
    W->>W: Compare to fix_commit
    W->>W: Score similarity
    W->>D: Cleanup sandbox
```

## Sandbox Environment

### Container Setup

```yaml
image: chronoforge/agent-sandbox:latest
network_mode: none  # No external access
volumes:
  - /git-cache/{repo_id}:/repo:ro  # Read-only repo
  - /tmp/eval-{run_id}:/output     # Patch output
environment:
  - CUTOFF_DATE=2024-03-15T00:00:00Z
  - BENCHMARK_ID=uuid
```

### Time Machine Tools

The agent receives these tools:

```python
def time_machine_code_retriever(path: str) -> str:
    """Get file content as it existed at pre_fix_commit."""
    return git_show(pre_fix_commit, path)

def time_machine_vector_search(query: str, k: int = 20) -> list[dict]:
    """Search knowledge base with temporal filter."""
    return qdrant_search(
        query=query,
        filter={"occurred_at": {"lt": cutoff_date}},
        limit=k
    )
```

### Agent Prompt

```
You are debugging a bug in a software project.
The current date is {cutoff_date}. You only have access to
information that existed before this date.

Use the provided tools:
- time_machine_code_retriever: Get file contents
- time_machine_vector_search: Search documentation and issues

Your task: Identify and fix the bug described in the issue.
Output a unified diff patch.
```

## Activities

### `create_sandbox`
Spins up Docker container with mounts and environment.

### `inject_tools`
Copies time machine Python client into container.

### `run_agent`
Executes agent loop:

- OpenAI-compatible chat endpoint
- Function calling for tools
- Max iterations: 20
- Timeout: 30 minutes

### `extract_patch`
Reads agent's output patch from `/output/fix.patch`.

### `compare_patches`
Scores similarity to known fix:

```python
def compare_patches(agent_patch: str, fix_patch: str) -> Score:
    # Edit distance normalized
    edit_similarity = 1 - (levenshtein(agent_patch, fix_patch) / max_len)

    # Semantic similarity via embeddings
    semantic_similarity = cosine(embed(agent_patch), embed(fix_patch))

    # Files overlap
    files_overlap = jaccard(agent_files, fix_files)

    return Score(
        edit_similarity=edit_similarity,
        semantic_similarity=semantic_similarity,
        files_overlap=files_overlap,
        overall=(edit_similarity + semantic_similarity + files_overlap) / 3
    )
```

### `cleanup_sandbox`
Removes container and temporary volumes.

## Output

Evaluation results stored in LakeFS:

```
branch: eval/{benchmark_id}/{run_id}
files:
  - agent_patch.diff
  - agent_log.jsonl
  - score.json
  - metadata.json
```

PostgreSQL record:

```json
{
  "evaluation_id": "uuid",
  "benchmark_id": "uuid",
  "agent_model": "gpt-4",
  "score": {
    "edit_similarity": 0.72,
    "semantic_similarity": 0.85,
    "files_overlap": 0.66,
    "overall": 0.74
  },
  "duration_seconds": 342,
  "iterations": 12,
  "created_at": "2025-11-21T10:00:00Z"
}
```

## Scoring Interpretation

| Score | Interpretation |
|-------|----------------|
| 0.9+ | Near-identical fix |
| 0.7-0.9 | Correct approach, minor differences |
| 0.5-0.7 | Partial fix, missing components |
| <0.5 | Different approach or incorrect |
