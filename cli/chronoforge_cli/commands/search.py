"""Search commands - the time machine interface."""

import click
import httpx
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()


@click.command()
@click.argument("query")
@click.option("--repo-id", required=True, help="Repository ID to search")
@click.option("--cutoff", help="Time travel cutoff (ISO 8601 format, e.g., 2023-07-12T00:00:00Z)")
@click.option("--limit", default=10, help="Number of results to return")
@click.option("--source-type", multiple=True, help="Filter by source type (github_issue, github_pr, code, etc.)")
@click.pass_context
def search(ctx, query: str, repo_id: str, cutoff: str | None, limit: int, source_type: tuple):
    """
    Search the knowledge lake with optional time-travel cutoff.

    This is the core "time machine" search. When a cutoff is provided,
    only information that existed before that timestamp will be returned.

    Examples:

        # Search for memory-related issues
        chronoforge search "memory leak" --repo-id abc123

        # Time-travel search: only results from before July 2023
        chronoforge search "authentication bug" --repo-id abc123 --cutoff 2023-07-01T00:00:00Z

        # Filter to only GitHub issues
        chronoforge search "api error" --repo-id abc123 --source-type github_issue
    """
    api_url = ctx.obj["api_url"]

    request_data = {
        "query": query,
        "repo_id": repo_id,
        "limit": limit,
    }

    if cutoff:
        request_data["cutoff"] = cutoff
    if source_type:
        request_data["source_types"] = list(source_type)

    try:
        with console.status("Searching..."):
            response = httpx.post(f"{api_url}/search", json=request_data, timeout=30.0)
            response.raise_for_status()
            data = response.json()

        results = data.get("results", [])

        if not results:
            console.print("[yellow]No results found.[/yellow]")
            return

        console.print(f"\n[bold]Search Results[/bold] ({len(results)} found)")

        if cutoff:
            console.print(f"[dim]Time-travel cutoff: {cutoff}[/dim]")

        console.print()

        for i, result in enumerate(results, 1):
            score = result.get("score", 0)
            source_type = result.get("source_type", "unknown")
            source_id = result.get("source_id", "")
            occurred_at = result.get("occurred_at", "")[:10]
            content = result.get("content", "")[:200]

            # Color by source type
            type_colors = {
                "github_issue": "cyan",
                "github_pr": "green",
                "code": "yellow",
                "discord": "magenta",
                "reddit": "red",
            }
            color = type_colors.get(source_type, "white")

            panel = Panel(
                f"{content}...",
                title=f"[{color}]{source_type}[/{color}] - {source_id} ({occurred_at})",
                subtitle=f"Score: {score:.3f}",
                border_style=color,
            )
            console.print(panel)

    except httpx.HTTPStatusError as e:
        error = e.response.json().get("detail", str(e))
        console.print(f"[red]Error: {error}[/red]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
