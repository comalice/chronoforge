"""File-related MCP tools: read, list, log, diff."""

import subprocess
from typing import Any

from .base import MCPTool, RepoContext, MCPError, format_code_with_lines
from app.services.treesitter import treesitter_service


class ReadTool(MCPTool):
    """Read file content."""

    name = "read"
    description = """Read file content at the current commit.
Use this to examine source code, configs, or documentation."""

    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "File path relative to repo root",
            },
            "start_line": {
                "type": "integer",
                "description": "Start line (1-indexed, optional)",
            },
            "end_line": {
                "type": "integer",
                "description": "End line (inclusive, optional)",
            },
        },
        "required": ["path"],
    }

    async def execute(self, params: dict, ctx: RepoContext, db) -> Any:
        path = params["path"]
        start_line = params.get("start_line")
        end_line = params.get("end_line")

        try:
            result = subprocess.run(
                ["git", "show", f"{ctx.commit}:{path}"],
                cwd=ctx.git_path,
                capture_output=True,
                text=True,
                check=True,
            )
            content = result.stdout
        except subprocess.CalledProcessError:
            raise MCPError(code=1003, message=f"File not found: {path}")

        lines = content.split("\n")
        total_lines = len(lines)

        # Apply line range if specified
        if start_line or end_line:
            start_idx = (start_line - 1) if start_line else 0
            end_idx = end_line if end_line else total_lines
            lines = lines[start_idx:end_idx]
            display_start = start_line or 1
        else:
            display_start = 1

        # Detect language
        language = treesitter_service.get_language_for_file(path) or "text"

        return {
            "path": path,
            "commit": ctx.commit[:8],
            "language": language,
            "total_lines": total_lines,
            "content": format_code_with_lines("\n".join(lines), display_start),
        }


class ListTool(MCPTool):
    """List directory contents."""

    name = "list"
    description = """List directory contents at the current commit.
Use this to explore repository structure."""

    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Directory path (default: repo root)",
                "default": "",
            },
            "pattern": {
                "type": "string",
                "description": "Glob pattern to filter (e.g., '*.py')",
            },
        },
    }

    async def execute(self, params: dict, ctx: RepoContext, db) -> Any:
        path = params.get("path", "").strip("/")
        pattern = params.get("pattern")

        try:
            # List tree at path
            cmd = ["git", "ls-tree", "--name-only", ctx.commit]
            if path:
                cmd.append(f"{path}/")

            result = subprocess.run(
                cmd,
                cwd=ctx.git_path,
                capture_output=True,
                text=True,
                check=True,
            )
        except subprocess.CalledProcessError:
            raise MCPError(code=1003, message=f"Path not found: {path}")

        entries = []
        for name in result.stdout.strip().split("\n"):
            if not name:
                continue

            # Check if it's a directory by trying to ls-tree it
            full_path = f"{path}/{name}".strip("/") if path else name

            # Filter by pattern if specified
            if pattern:
                import fnmatch
                if not fnmatch.fnmatch(name, pattern):
                    continue

            # Determine type (file vs directory)
            type_check = subprocess.run(
                ["git", "ls-tree", ctx.commit, full_path],
                cwd=ctx.git_path,
                capture_output=True,
                text=True,
            )
            is_dir = "tree" in type_check.stdout.split()[1] if type_check.stdout else False

            entries.append({
                "name": name,
                "type": "directory" if is_dir else "file",
                "path": full_path,
            })

        return {
            "path": path or "/",
            "entries": sorted(entries, key=lambda e: (e["type"] != "directory", e["name"])),
        }


class LogTool(MCPTool):
    """View git commit history."""

    name = "log"
    description = """View commit history for a file or the entire repository.
Use this to understand recent changes."""

    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Filter to specific file/directory",
            },
            "limit": {
                "type": "integer",
                "description": "Max commits to show (default: 20)",
                "default": 20,
            },
            "grep": {
                "type": "string",
                "description": "Filter by commit message pattern",
            },
        },
    }

    async def execute(self, params: dict, ctx: RepoContext, db) -> Any:
        path = params.get("path")
        limit = min(params.get("limit", 20), 100)
        grep = params.get("grep")

        cmd = [
            "git", "log",
            f"-{limit}",
            "--format=%H|%an|%aI|%s",
        ]

        if grep:
            cmd.extend(["--grep", grep, "-i"])

        if path:
            cmd.extend(["--", path])

        result = subprocess.run(
            cmd,
            cwd=ctx.git_path,
            capture_output=True,
            text=True,
        )

        commits = []
        for line in result.stdout.strip().split("\n"):
            if not line:
                continue
            parts = line.split("|", 3)
            if len(parts) >= 4:
                commits.append({
                    "hash": parts[0][:8],
                    "author": parts[1],
                    "date": parts[2],
                    "message": parts[3],
                })

        return {
            "path": path,
            "commits": commits,
            "total": len(commits),
        }


class DiffTool(MCPTool):
    """Show diff for a commit."""

    name = "diff"
    description = """Show the changes introduced by a commit.
Use this to understand what changed in a specific commit."""

    parameters = {
        "type": "object",
        "properties": {
            "commit": {
                "type": "string",
                "description": "Commit hash",
            },
            "path": {
                "type": "string",
                "description": "Filter to specific file",
            },
        },
        "required": ["commit"],
    }

    async def execute(self, params: dict, ctx: RepoContext, db) -> Any:
        commit = params["commit"]
        path = params.get("path")

        # Get commit info
        info_result = subprocess.run(
            ["git", "log", "-1", "--format=%H|%P|%an|%s", commit],
            cwd=ctx.git_path,
            capture_output=True,
            text=True,
        )

        if not info_result.stdout.strip():
            raise MCPError(code=1005, message=f"Commit not found: {commit}")

        parts = info_result.stdout.strip().split("|", 3)
        full_hash = parts[0]
        parent = parts[1].split()[0] if parts[1] else None
        author = parts[2]
        message = parts[3] if len(parts) > 3 else ""

        # Get diff
        cmd = ["git", "diff", f"{parent}..{commit}" if parent else f"{commit}^..{commit}"]
        if path:
            cmd.extend(["--", path])

        diff_result = subprocess.run(
            cmd,
            cwd=ctx.git_path,
            capture_output=True,
            text=True,
        )

        # Get files changed
        files_cmd = ["git", "diff", "--name-status", f"{parent}..{commit}" if parent else f"{commit}^..{commit}"]
        files_result = subprocess.run(
            files_cmd,
            cwd=ctx.git_path,
            capture_output=True,
            text=True,
        )

        files = []
        status_map = {"A": "added", "M": "modified", "D": "deleted", "R": "renamed"}
        for line in files_result.stdout.strip().split("\n"):
            if line:
                parts = line.split("\t")
                if len(parts) >= 2:
                    files.append({
                        "status": status_map.get(parts[0][0], "modified"),
                        "path": parts[1],
                    })

        return {
            "commit": full_hash[:8],
            "parent": parent[:8] if parent else None,
            "author": author,
            "message": message,
            "files": files,
            "diff": diff_result.stdout[:10000],  # Truncate very long diffs
        }
