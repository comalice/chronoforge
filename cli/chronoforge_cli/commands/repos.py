"""Repository management commands."""

import click
import httpx
from rich.console import Console
from rich.table import Table

console = Console()


@click.group()
def repos():
    """Manage repositories."""
    pass


@repos.command("list")
@click.option("--limit", default=20, help="Number of repos to show")
@click.pass_context
def list_repos(ctx, limit: int):
    """List all repositories."""
    api_url = ctx.obj["api_url"]

    try:
        response = httpx.get(f"{api_url}/repos", params={"page_size": limit})
        response.raise_for_status()
        data = response.json()

        table = Table(title="Repositories")
        table.add_column("ID", style="dim")
        table.add_column("Name")
        table.add_column("Branch")
        table.add_column("Last Commit", style="cyan")
        table.add_column("Created")

        for repo in data.get("repos", []):
            table.add_row(
                repo["id"][:8],
                f"{repo['owner']}/{repo['name']}",
                repo["default_branch"],
                (repo.get("last_ingested_commit") or "-")[:7],
                repo["created_at"][:10],
            )

        console.print(table)
        console.print(f"\nTotal: {data.get('total', 0)} repositories")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@repos.command("add")
@click.argument("url")
@click.pass_context
def add_repo(ctx, url: str):
    """Add a new repository."""
    api_url = ctx.obj["api_url"]

    try:
        with console.status("Adding repository..."):
            response = httpx.post(f"{api_url}/repos", json={"url": url}, timeout=30.0)
            response.raise_for_status()
            data = response.json()

        console.print(f"[green]Repository added successfully![/green]")
        console.print(f"  ID: {data['id']}")
        console.print(f"  Name: {data['owner']}/{data['name']}")
        console.print(f"\nOnboarding workflow has been started.")

    except httpx.HTTPStatusError as e:
        error = e.response.json().get("detail", str(e))
        console.print(f"[red]Error: {error}[/red]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@repos.command("show")
@click.argument("repo_id")
@click.pass_context
def show_repo(ctx, repo_id: str):
    """Show repository details."""
    api_url = ctx.obj["api_url"]

    try:
        response = httpx.get(f"{api_url}/repos/{repo_id}")
        response.raise_for_status()
        repo = response.json()

        console.print(f"\n[bold]{repo['owner']}/{repo['name']}[/bold]")
        console.print(f"  URL: {repo['url']}")
        console.print(f"  Branch: {repo['default_branch']}")
        console.print(f"  Last Commit: {repo.get('last_ingested_commit') or 'Never ingested'}")
        console.print(f"  Created: {repo['created_at']}")

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Repository not found[/red]")
        else:
            console.print(f"[red]Error: {e}[/red]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@repos.command("delete")
@click.argument("repo_id")
@click.option("--force", is_flag=True, help="Skip confirmation")
@click.pass_context
def delete_repo(ctx, repo_id: str, force: bool):
    """Delete a repository."""
    api_url = ctx.obj["api_url"]

    if not force:
        if not click.confirm(f"Are you sure you want to delete repository {repo_id}?"):
            console.print("Cancelled.")
            return

    try:
        response = httpx.delete(f"{api_url}/repos/{repo_id}")
        response.raise_for_status()
        console.print(f"[green]Repository deleted.[/green]")

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Repository not found[/red]")
        else:
            console.print(f"[red]Error: {e}[/red]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@repos.command("ingest")
@click.argument("repo_id")
@click.option("--full", is_flag=True, help="Run full ingestion (not incremental)")
@click.pass_context
def ingest_repo(ctx, repo_id: str, full: bool):
    """Start ingestion for a repository."""
    api_url = ctx.obj["api_url"]

    try:
        with console.status("Starting ingestion..."):
            response = httpx.post(
                f"{api_url}/jobs/ingestion",
                json={"repo_id": repo_id, "full": full},
            )
            response.raise_for_status()
            data = response.json()

        console.print(f"[green]Ingestion started![/green]")
        console.print(f"  Workflow ID: {data['workflow_id']}")
        console.print(f"\nTrack progress with: chronoforge jobs show {data['workflow_id']}")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
