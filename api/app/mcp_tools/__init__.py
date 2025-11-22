"""MCP tools for ChronoForge dev assistant mode."""

from .base import MCPTool, RepoContext, MCPError
from .search import SearchTool
from .files import ReadTool, ListTool, LogTool, DiffTool
from .code import SymbolTool, OutlineTool
from .github import IssueTool

# Registry of all available tools
TOOLS: dict[str, MCPTool] = {
    "search": SearchTool(),
    "read": ReadTool(),
    "list": ListTool(),
    "log": LogTool(),
    "diff": DiffTool(),
    "symbol": SymbolTool(),
    "outline": OutlineTool(),
    "issue": IssueTool(),
}


def get_tool_definitions() -> list[dict]:
    """Get tool definitions for MCP protocol."""
    return [tool.get_definition() for tool in TOOLS.values()]


async def execute_tool(name: str, params: dict, ctx: RepoContext, db) -> dict:
    """Execute a tool by name."""
    if name not in TOOLS:
        raise MCPError(code=1005, message=f"Unknown tool: {name}")

    tool = TOOLS[name]
    return await tool.execute(params, ctx, db)


__all__ = [
    "TOOLS",
    "get_tool_definitions",
    "execute_tool",
    "MCPTool",
    "RepoContext",
    "MCPError",
]
