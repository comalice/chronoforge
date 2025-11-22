"""GitHub-related MCP tools: issue."""

from typing import Any

from .base import MCPTool, RepoContext, MCPError
from app.services.qdrant import get_qdrant, get_collection_name


class IssueTool(MCPTool):
    """Get GitHub issue or PR details."""

    name = "issue"
    description = """Get a GitHub issue or pull request with comments.
Use this to understand bug reports, feature requests, or code reviews."""

    parameters = {
        "type": "object",
        "properties": {
            "number": {
                "type": "integer",
                "description": "Issue or PR number",
            },
            "type": {
                "type": "string",
                "enum": ["issue", "pr"],
                "description": "Type (auto-detected if not specified)",
            },
        },
        "required": ["number"],
    }

    async def execute(self, params: dict, ctx: RepoContext, db) -> Any:
        number = params["number"]
        item_type = params.get("type")

        client = get_qdrant()
        collection_name = get_collection_name(ctx.owner, ctx.name)

        # Try to find the issue/PR in Qdrant
        # Issues are stored with source_id like "issue-123" or "pr-123"
        source_ids = []
        if item_type == "issue":
            source_ids = [f"issue-{number}"]
        elif item_type == "pr":
            source_ids = [f"pr-{number}"]
        else:
            # Try both
            source_ids = [f"issue-{number}", f"pr-{number}"]

        for source_id in source_ids:
            try:
                # Scroll to find by source_id
                results, _ = client.scroll(
                    collection_name=collection_name,
                    scroll_filter={
                        "must": [
                            {"key": "source_id", "match": {"value": source_id}}
                        ]
                    },
                    limit=1,
                    with_payload=True,
                )

                if results:
                    payload = results[0].payload
                    detected_type = "pr" if "pr-" in source_id else "issue"

                    return {
                        "found": True,
                        "type": detected_type,
                        "number": number,
                        "title": payload.get("title", ""),
                        "body": payload.get("content", ""),
                        "state": payload.get("state", "unknown"),
                        "author": payload.get("author", ""),
                        "created_at": payload.get("occurred_at", ""),
                        "labels": payload.get("labels", []),
                        "comments": payload.get("comments", []),
                    }

            except Exception:
                continue

        # Not found in Qdrant - return helpful message
        return {
            "found": False,
            "number": number,
            "message": f"Issue/PR #{number} not found. It may not have been indexed yet. "
                       "Run 'chronoforge sync' to update the index.",
        }
