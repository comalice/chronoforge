# ChronoForge MCP Specification (Simplified)
**Date: November 21, 2025**
**Status: Draft v2**

## 1. Overview

This specification defines how AI agents access ChronoForge's knowledge base during evaluation. Rather than a separate service, MCP endpoints are integrated into the existing FastAPI application.

### 1.1 Design Principles

1. **No new containers** - MCP routes added to existing FastAPI
2. **Minimal storage** - Only persist what's expensive to recompute (symbols)
3. **On-demand parsing** - Call graphs, imports parsed at query time via tree-sitter
4. **Few tools, high value** - 8 tools covering 95% of use cases
5. **Server-side enforcement** - All cutoff filtering happens in FastAPI

### 1.2 Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                       Agent Sandbox                              │
│   Agent ──HTTP──► FastAPI :8001/mcp/*                           │
│                   (X-Sandbox-ID header)                          │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                         FastAPI                                  │
│                                                                  │
│   /repos    /benchmarks    /search    /jobs    /mcp/*           │
│                                         │                        │
│                            ┌────────────┴────────────┐          │
│                            ▼            ▼            ▼          │
│                       qdrant.py    symbols.py   treesitter.py   │
└─────────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
    ┌─────────┐         ┌──────────┐         ┌─────────┐
    │ Qdrant  │         │PostgreSQL│         │   Git   │
    │(vectors)│         │(symbols) │         │ (bare)  │
    └─────────┘         └──────────┘         └─────────┘
```

---

## 2. Sandbox Context

Every MCP request includes `X-Sandbox-ID` header. Context stored in PostgreSQL:

```sql
CREATE TABLE sandboxes (
    id TEXT PRIMARY KEY,
    repo_id UUID REFERENCES repos(id) ON DELETE CASCADE NOT NULL,
    benchmark_id UUID REFERENCES benchmarks(id) ON DELETE CASCADE NOT NULL,
    commit_hash TEXT NOT NULL,
    cutoff_time TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_sandboxes_expires ON sandboxes(expires_at);
```

Lookup is a single query (~1ms). No Redis needed.

---

## 3. Tools (8 Total)

### 3.1 `search` - Semantic Search

Search across code, issues, and PRs with time filtering.

```yaml
name: search
description: |
  Semantic search across the codebase and GitHub data.
  All results filtered to before the cutoff time.

parameters:
  query: string (required)
  types: array of "code" | "issue" | "pr" (default: all)
  limit: integer (default: 20, max: 50)

returns:
  results:
    - score: float
      type: "code" | "issue" | "pr"
      content: string
      file_path: string (for code)
      number: integer (for issue/pr)
      occurred_at: datetime
```

**Implementation:**
1. Embed query via TEI
2. Qdrant search with `occurred_at < cutoff_time` filter
3. Optionally filter by `source_type`

---

### 3.2 `read` - Read File Content

Read file at sandboxed commit or specific historical commit.

```yaml
name: read
description: |
  Read file content. Defaults to the pre-fix commit.
  Specify commit to read historical versions (must be before cutoff).

parameters:
  path: string (required)
  commit: string (optional, defaults to sandbox commit)
  start_line: integer (optional)
  end_line: integer (optional)

returns:
  path: string
  commit: string
  content: string (with line numbers)
  language: string
  total_lines: integer
```

**Implementation:**
```bash
git show {commit}:{path}
```

**Output format:**
```
   1 │ def allocate(self, size: int) -> int:
   2 │     """Allocate size bytes from the pool."""
   3 │     size_class = self._size_class(size)
   4 │     return self.pools[size_class].get()
```

---

### 3.3 `list` - List Directory

List files and directories.

```yaml
name: list
description: |
  List directory contents at the sandboxed commit.

parameters:
  path: string (default: repo root)
  pattern: string (optional glob, e.g. "*.py")

returns:
  path: string
  entries:
    - name: string
      type: "file" | "directory"
      path: string
```

**Implementation:**
```bash
git ls-tree {commit} {path}
```

---

### 3.4 `log` - Git History

View commit history filtered by cutoff.

```yaml
name: log
description: |
  View commit history. Only shows commits before cutoff time.

parameters:
  path: string (optional, filter to file/directory)
  limit: integer (default: 20)
  grep: string (optional, filter by message)

returns:
  commits:
    - hash: string
      author: string
      date: datetime
      message: string
      files_changed: integer
```

**Implementation:**
```bash
git log --before={cutoff} --format=... -- {path}
```

---

### 3.5 `diff` - Show Changes

Show diff for a commit or between commits.

```yaml
name: diff
description: |
  Show diff for a commit. Commit must be before cutoff time.

parameters:
  commit: string (required)
  path: string (optional, filter to file)

returns:
  commit: string
  parent: string
  files:
    - path: string
      status: "added" | "modified" | "deleted"
      additions: integer
      deletions: integer
  diff: string (unified diff)
```

---

### 3.6 `symbol` - Symbol Information

Get symbol definition with call relationships (computed on-demand).

```yaml
name: symbol
description: |
  Find a symbol's definition and its relationships.
  Returns what this symbol calls and what calls it.

parameters:
  name: string (required)
  file: string (optional, narrow search)
  kind: "function" | "class" | "method" (optional filter)

returns:
  found: boolean
  symbol:
    name: string
    qualified_name: string
    kind: string
    file_path: string
    lines: [start, end]
    signature: string
    body: string
    calls:        # computed on-demand via tree-sitter
      - name: string
        file: string
        line: integer
    called_by:    # from symbols table + grep
      - name: string
        file: string
        line: integer
  alternatives: array (if ambiguous)
```

**Implementation:**
1. Query `symbols` table for definition
2. Parse file with tree-sitter to find outgoing calls
3. Query `symbols` table + grep for incoming calls (callers)

---

### 3.7 `outline` - File Structure

Get structural overview of a file.

```yaml
name: outline
description: |
  Get all symbols defined in a file.
  Use to understand file organization before diving in.

parameters:
  path: string (required)

returns:
  path: string
  language: string
  imports:
    - module: string
      line: integer
  symbols:
    - name: string
      kind: string
      signature: string
      lines: [start, end]
      children: array (nested symbols)
```

**Implementation:**
1. Parse file with tree-sitter (on-demand)
2. Extract all symbol definitions
3. Build tree from nesting structure

---

### 3.8 `issue` - GitHub Issue/PR

Get issue or PR with comments.

```yaml
name: issue
description: |
  Get a GitHub issue or pull request.
  Only returns if created before cutoff. Comments after cutoff filtered.

parameters:
  number: integer (required)
  type: "issue" | "pr" (default: auto-detect)

returns:
  found: boolean
  type: "issue" | "pr"
  number: integer
  title: string
  body: string
  state: string
  author: string
  created_at: datetime
  labels: array
  comments:
    - author: string
      body: string
      created_at: datetime
  # PR-specific fields:
  files_changed: array (for PRs)
  reviews: array (for PRs)
```

**Implementation:**
1. Query Qdrant for `source_id = "issue-{number}"` or `"pr-{number}"`
2. Filter comments by `occurred_at < cutoff_time`

---

## 4. Symbol Storage

Only symbols are pre-computed (cheap to extract, expensive to search without index).

```sql
CREATE TABLE symbols (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    repo_id UUID REFERENCES repos(id) ON DELETE CASCADE NOT NULL,
    commit_hash TEXT NOT NULL,

    name TEXT NOT NULL,
    qualified_name TEXT NOT NULL,
    kind TEXT NOT NULL,  -- function, method, class, const

    file_path TEXT NOT NULL,
    start_line INT NOT NULL,
    end_line INT NOT NULL,

    signature TEXT,

    UNIQUE(repo_id, commit_hash, qualified_name)
);

CREATE INDEX idx_symbols_name ON symbols(repo_id, name);
CREATE INDEX idx_symbols_file ON symbols(repo_id, file_path);
```

**Not stored (computed on-demand):**
- Call graph edges → tree-sitter parse at query time
- Import statements → tree-sitter parse at query time
- Scope analysis → tree-sitter parse at query time

---

## 5. Implementation

### 5.1 New Files in `api/app/`

```
api/app/
├── routers/
│   └── mcp.py                 # NEW: MCP endpoints
├── services/
│   ├── symbols.py             # NEW: Symbol table queries
│   └── treesitter.py          # NEW: On-demand AST parsing
└── mcp_tools/                 # NEW: Tool implementations
    ├── __init__.py
    ├── base.py                # Base class with cutoff enforcement
    ├── search.py              # search tool
    ├── files.py               # read, list, log, diff tools
    ├── code.py                # symbol, outline tools
    └── github.py              # issue tool
```

### 5.2 MCP Router

```python
# api/app/routers/mcp.py

from fastapi import APIRouter, Header, HTTPException, Depends
from ..services.database import get_db
from ..mcp_tools import execute_tool

router = APIRouter(prefix="/mcp", tags=["mcp"])

async def get_sandbox_context(
    x_sandbox_id: str = Header(...),
    db = Depends(get_db)
) -> SandboxContext:
    """Load sandbox context from database."""
    result = await db.execute(
        "SELECT repo_id, commit_hash, cutoff_time FROM sandboxes WHERE id = $1",
        x_sandbox_id
    )
    row = result.fetchone()
    if not row:
        raise HTTPException(404, "Sandbox not found")
    return SandboxContext(
        sandbox_id=x_sandbox_id,
        repo_id=row.repo_id,
        commit=row.commit_hash,
        cutoff_time=row.cutoff_time,
    )

@router.get("/tools")
async def list_tools():
    """List available tools with schemas."""
    return {"tools": get_tool_definitions()}

@router.post("/tools/{tool_name}")
async def call_tool(
    tool_name: str,
    params: dict,
    ctx: SandboxContext = Depends(get_sandbox_context),
    db = Depends(get_db),
):
    """Execute a tool with sandbox context."""
    result = await execute_tool(tool_name, params, ctx, db)
    return result
```

### 5.3 Base Tool Class

```python
# api/app/mcp_tools/base.py

from dataclasses import dataclass
from datetime import datetime
from typing import Any

@dataclass
class SandboxContext:
    sandbox_id: str
    repo_id: str
    commit: str
    cutoff_time: datetime
    git_path: str = None  # Populated from repos table

class MCPTool:
    name: str
    description: str

    async def execute(self, params: dict, ctx: SandboxContext, db) -> Any:
        raise NotImplementedError

    def validate_cutoff(self, date: datetime, ctx: SandboxContext):
        """Raise if date is after cutoff."""
        if date > ctx.cutoff_time:
            raise CutoffViolation(
                f"Cannot access data from {date}; cutoff is {ctx.cutoff_time}"
            )
```

### 5.4 Tree-sitter Service

```python
# api/app/services/treesitter.py

from tree_sitter_languages import get_parser, get_language
from dataclasses import dataclass

LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".c": "c",
    ".cpp": "cpp",
    ".rb": "ruby",
}

@dataclass
class Symbol:
    name: str
    qualified_name: str
    kind: str
    start_line: int
    end_line: int
    signature: str
    children: list

@dataclass
class CallSite:
    name: str
    line: int

class TreeSitterService:
    def __init__(self):
        self._parsers = {}

    def get_parser(self, language: str):
        if language not in self._parsers:
            self._parsers[language] = get_parser(language)
        return self._parsers[language]

    def parse_file(self, content: str, language: str):
        """Parse file content and return AST."""
        parser = self.get_parser(language)
        return parser.parse(content.encode())

    def extract_symbols(self, content: str, language: str) -> list[Symbol]:
        """Extract all symbol definitions from file."""
        tree = self.parse_file(content, language)
        # Walk AST, extract function/class/method definitions
        # Implementation varies by language
        ...

    def extract_calls(self, content: str, language: str,
                      function_range: tuple[int, int]) -> list[CallSite]:
        """Extract all function calls within a range."""
        tree = self.parse_file(content, language)
        # Find call expressions within the given line range
        ...

    def extract_imports(self, content: str, language: str) -> list[dict]:
        """Extract import statements."""
        tree = self.parse_file(content, language)
        # Find import/require/use statements
        ...

# Global instance
treesitter = TreeSitterService()
```

### 5.5 Symbol Tool Implementation

```python
# api/app/mcp_tools/code.py

from .base import MCPTool, SandboxContext
from ..services.treesitter import treesitter
from ..services.symbols import find_symbol, find_callers
import subprocess

class SymbolTool(MCPTool):
    name = "symbol"
    description = "Find a symbol's definition and its relationships."

    async def execute(self, params: dict, ctx: SandboxContext, db):
        name = params["name"]
        file_hint = params.get("file")
        kind_filter = params.get("kind")

        # 1. Find symbol in database
        symbol = await find_symbol(
            db, ctx.repo_id, ctx.commit, name, file_hint, kind_filter
        )

        if not symbol:
            return {"found": False, "alternatives": []}

        # 2. Get file content
        content = subprocess.check_output(
            ["git", "show", f"{ctx.commit}:{symbol.file_path}"],
            cwd=ctx.git_path
        ).decode()

        # 3. Extract body
        lines = content.split('\n')
        body = '\n'.join(lines[symbol.start_line-1:symbol.end_line])

        # 4. Parse for outgoing calls (on-demand)
        language = get_language_for_file(symbol.file_path)
        calls = treesitter.extract_calls(
            content, language, (symbol.start_line, symbol.end_line)
        )

        # 5. Find callers (from symbols table + pattern match)
        callers = await find_callers(db, ctx.repo_id, ctx.commit, name)

        return {
            "found": True,
            "symbol": {
                "name": symbol.name,
                "qualified_name": symbol.qualified_name,
                "kind": symbol.kind,
                "file_path": symbol.file_path,
                "lines": [symbol.start_line, symbol.end_line],
                "signature": symbol.signature,
                "body": format_code(body, language, symbol.start_line),
                "calls": [{"name": c.name, "line": c.line} for c in calls],
                "called_by": callers,
            }
        }
```

---

## 6. Ingestion Changes

### 6.1 New Activity

```python
# workers/activities/symbol_activities.py

@activity.defn
async def extract_symbols(repo_id: str, git_path: str, commit: str) -> dict:
    """
    Extract symbols from all code files and store in PostgreSQL.
    """
    # Get file list
    files = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", commit],
        cwd=git_path
    ).decode().strip().split('\n')

    symbols = []
    for file_path in files:
        language = get_language_for_file(file_path)
        if not language:
            continue

        content = subprocess.check_output(
            ["git", "show", f"{commit}:{file_path}"],
            cwd=git_path
        ).decode()

        file_symbols = treesitter.extract_symbols(content, language)
        for sym in file_symbols:
            symbols.append({
                "repo_id": repo_id,
                "commit_hash": commit,
                "name": sym.name,
                "qualified_name": sym.qualified_name,
                "kind": sym.kind,
                "file_path": file_path,
                "start_line": sym.start_line,
                "end_line": sym.end_line,
                "signature": sym.signature,
            })

        activity.heartbeat()

    # Bulk insert to PostgreSQL
    await bulk_insert_symbols(symbols)

    return {"symbols_extracted": len(symbols), "files_processed": len(files)}
```

### 6.2 Workflow Update

```python
# workers/workflows/onboard_repo.py

@workflow.defn
class OnboardRepoWorkflow:
    @workflow.run
    async def run(self, repo_id: str, repo_url: str):
        # ... existing steps ...

        # After embedding, extract symbols
        await workflow.execute_activity(
            extract_symbols,
            args=[repo_id, git_path, commit],
            start_to_close_timeout=timedelta(hours=1),
            heartbeat_timeout=timedelta(minutes=5),
        )

        # ... rest of workflow ...
```

---

## 7. Context Building (Inlined)

Pre-fetch context happens inside `setup_sandbox`, not as a separate activity:

```python
# workers/activities/sandbox_activities.py

@activity.defn
async def setup_sandbox(benchmark_id: str, agent_config: dict) -> dict:
    benchmark = await get_benchmark(benchmark_id)
    repo = await get_repo(benchmark.repo_id)

    sandbox_id = f"sandbox-{uuid4().hex[:12]}"

    # Create sandbox record
    await create_sandbox(
        id=sandbox_id,
        repo_id=benchmark.repo_id,
        benchmark_id=benchmark_id,
        commit_hash=benchmark.pre_fix_commit,
        cutoff_time=benchmark.merged_at,
        expires_at=datetime.utcnow() + timedelta(hours=2),
    )

    # Build initial context (inlined, not separate activity)
    context = await build_initial_context(benchmark, repo)

    return {
        "sandbox_id": sandbox_id,
        "commit": benchmark.pre_fix_commit,
        "cutoff_time": benchmark.merged_at.isoformat(),
        "initial_context": context,  # Goes into agent system prompt
    }

async def build_initial_context(benchmark, repo) -> str:
    """Build markdown context for agent's system prompt."""
    sections = []

    # 1. Bug description (if linked issue)
    if benchmark.issue_url:
        issue = await fetch_issue_content(benchmark.issue_number)
        sections.append(f"## Bug Report\n\n{issue}")

    # 2. Files changed in fix (pre-fix versions)
    sections.append("## Relevant Files\n")
    for path in benchmark.src_files_changed[:5]:  # Limit to 5 files
        content = git_show(repo.git_path, benchmark.pre_fix_commit, path)
        sections.append(f"### {path}\n```\n{content}\n```\n")

    # 3. Test files
    sections.append("## Test Files\n")
    for path in benchmark.test_files_changed[:3]:  # Limit to 3
        content = git_show(repo.git_path, benchmark.pre_fix_commit, path)
        sections.append(f"### {path}\n```\n{content}\n```\n")

    return "\n".join(sections)
```

---

## 8. Error Handling

```python
class MCPError(Exception):
    def __init__(self, code: int, message: str, details: dict = None):
        self.code = code
        self.message = message
        self.details = details or {}

class CutoffViolation(MCPError):
    def __init__(self, message: str, requested: datetime, cutoff: datetime):
        super().__init__(
            code=1002,
            message=message,
            details={"requested": requested.isoformat(), "cutoff": cutoff.isoformat()}
        )

class SymbolNotFound(MCPError):
    def __init__(self, name: str):
        super().__init__(code=1004, message=f"Symbol not found: {name}")

# Error codes
ERRORS = {
    1001: "Sandbox not found",
    1002: "Cutoff violation",
    1003: "File not found",
    1004: "Symbol not found",
    1005: "Invalid parameters",
}
```

---

## 9. Output Formatting

All tools return LLM-optimized output.

### Code with Line Numbers
```
  45 │ def allocate(self, size: int) -> int:
  46 │     """Allocate size bytes."""
  47 │     size_class = self._get_class(size)
  48 │     return self.pools[size_class].get()
```

### Symbol Information
```markdown
## allocate

**Kind:** method
**File:** src/allocator.py:45-48
**Signature:** `def allocate(self, size: int) -> int`

### Implementation
  45 │ def allocate(self, size: int) -> int:
  46 │     """Allocate size bytes."""
  47 │     size_class = self._get_class(size)
  48 │     return self.pools[size_class].get()

### Calls
- `_get_class` (line 47)
- `pools[].get` (line 48)

### Called By
- `Runtime.create_buffer` → src/runtime.py:67
- `test_allocate` → tests/test_alloc.py:12
```

### Search Results
```markdown
## Search: "memory leak"

### 1. Issue #234 (score: 0.92)
**Created:** 2023-06-10
Memory leak in long-running processes...

### 2. src/allocator.py:45-48 (score: 0.85)
```python
def allocate(self, size: int) -> int:
    ...
```
```

---

## 10. Summary

### What Changed from v1

| Removed | Rationale |
|---------|-----------|
| Separate MCP server container | Merged into FastAPI |
| Redis | PostgreSQL sufficient |
| `call_edges` table | On-demand tree-sitter |
| `imports` table | On-demand tree-sitter |
| 7 tools | Consolidated to 8 |
| Separate context builder activity | Inlined into setup_sandbox |

### Final Component Count

| Component | Count |
|-----------|-------|
| New containers | 0 |
| New PostgreSQL tables | 2 (symbols, sandboxes) |
| New API routes | 2 (/mcp/tools, /mcp/tools/{name}) |
| New services | 2 (symbols.py, treesitter.py) |
| MCP tools | 8 |
| New worker activities | 1 (extract_symbols) |

### Tool Summary

| Tool | Purpose |
|------|---------|
| `search` | Semantic search across code, issues, PRs |
| `read` | Read file content at commit |
| `list` | List directory contents |
| `log` | Git commit history |
| `diff` | Show commit changes |
| `symbol` | Symbol definition + call relationships |
| `outline` | File structure overview |
| `issue` | GitHub issue/PR details |
