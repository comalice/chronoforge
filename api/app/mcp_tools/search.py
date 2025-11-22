"""Search MCP tool."""

from typing import Any

from app.services.qdrant import search_with_cutoff, get_collection_name
from app.services.embeddings import get_query_embedding

from .base import MCPTool, RepoContext


class SearchTool(MCPTool):
    """Semantic search across code, issues, and PRs."""

    name = "search"
    description = """Semantic search across the codebase and GitHub data.
Use this to find relevant code, issues, or discussions related to a topic."""

    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Natural language search query",
            },
            "types": {
                "type": "array",
                "items": {"type": "string", "enum": ["code", "issue", "pr"]},
                "description": "Filter by content type (default: all)",
            },
            "limit": {
                "type": "integer",
                "description": "Max results (default: 20, max: 50)",
                "default": 20,
            },
        },
        "required": ["query"],
    }

    async def execute(self, params: dict, ctx: RepoContext, db) -> Any:
        query = params["query"]
        types = params.get("types")
        limit = min(params.get("limit", 20), 50)

        # Map types to source_types
        source_type_map = {
            "code": "code",
            "issue": "github_issue",
            "pr": "github_pr",
        }
        source_types = None
        if types:
            source_types = [source_type_map.get(t, t) for t in types]

        # Get query embedding
        query_vector = await get_query_embedding(query)

        # Search Qdrant (no cutoff for dev mode)
        collection_name = get_collection_name(ctx.owner, ctx.name)
        results = await search_with_cutoff(
            collection_name=collection_name,
            query_vector=query_vector,
            cutoff=None,  # No cutoff for dev mode
            source_types=source_types,
            limit=limit,
        )

        # Format results
        formatted_results = []
        for r in results:
            result = {
                "score": round(r["score"], 3),
                "type": r.get("source_type", "unknown"),
                "content": r.get("content", "")[:500],  # Truncate long content
            }

            if r.get("source_type") == "code":
                result["file_path"] = r.get("file_path")
                result["start_line"] = r.get("start_line")
                result["end_line"] = r.get("end_line")
            elif r.get("source_type") in ("github_issue", "github_pr"):
                result["number"] = r.get("source_id", "").replace("issue-", "").replace("pr-", "")

            formatted_results.append(result)

        return {
            "query": query,
            "results": formatted_results,
            "total": len(formatted_results),
        }
