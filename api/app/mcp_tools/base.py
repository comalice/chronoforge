"""Base classes for MCP tools."""

from dataclasses import dataclass
from typing import Any


@dataclass
class RepoContext:
    """Context for MCP tool execution."""

    repo_id: str
    owner: str
    name: str
    commit: str  # HEAD commit
    git_path: str  # Path to bare git repo


class MCPError(Exception):
    """MCP tool error."""

    def __init__(self, code: int, message: str, details: dict | None = None):
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(message)


class MCPTool:
    """Base class for MCP tools."""

    name: str = ""
    description: str = ""
    parameters: dict = {}

    def get_definition(self) -> dict:
        """Get tool definition for MCP protocol."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }

    async def execute(self, params: dict, ctx: RepoContext, db) -> Any:
        """Execute the tool. Override in subclasses."""
        raise NotImplementedError


def format_code_with_lines(content: str, start_line: int = 1) -> str:
    """Format code with line numbers."""
    lines = content.split("\n")
    max_line = start_line + len(lines) - 1
    width = len(str(max_line))

    formatted = []
    for i, line in enumerate(lines, start=start_line):
        formatted.append(f"{i:>{width}} │ {line}")

    return "\n".join(formatted)
