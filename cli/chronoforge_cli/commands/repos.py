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
        table.add_column("Status")
        table.add_column("Branch")
        table.add_column("Last Commit", style="cyan")

        status_colors = {
            "pending": "yellow",
            "indexing": "cyan",
            "ready": "green",
            "error": "red",
        }

        for repo in data.get("repos", []):
            status = repo.get("status", "unknown")
            status_color = status_colors.get(status, "white")

            table.add_row(
                repo["id"][:8],
                f"{repo['owner']}/{repo['name']}",
                f"[{status_color}]{status}[/{status_color}]",
                repo["default_branch"],
                (repo.get("last_ingested_commit") or "-")[:7],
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
@click.option("--watch", "-w", is_flag=True, help="Watch for status changes")
@click.pass_context
def show_repo(ctx, repo_id: str, watch: bool):
    """Show repository details."""
    import time

    api_url = ctx.obj["api_url"]

    def fetch_and_display():
        response = httpx.get(f"{api_url}/repos/{repo_id}")
        response.raise_for_status()
        repo = response.json()

        status = repo.get("status", "unknown")
        status_colors = {
            "pending": "yellow",
            "indexing": "cyan",
            "ready": "green",
            "error": "red",
        }
        status_color = status_colors.get(status, "white")

        console.print(f"\n[bold]{repo['owner']}/{repo['name']}[/bold]")
        console.print(f"  ID:          {repo['id'][:8]}")
        console.print(f"  URL:         {repo['url']}")
        console.print(f"  Branch:      {repo['default_branch']}")
        console.print(f"  Status:      [{status_color}]{status}[/{status_color}]")
        console.print(f"  Last Commit: {(repo.get('last_ingested_commit') or '-')[:7]}")
        if repo.get('git_path'):
            console.print(f"  Git Path:    {repo['git_path']}")
        console.print(f"  Created:     {repo['created_at'][:19]}")
        console.print(f"  Updated:     {repo['updated_at'][:19]}")

        return status

    try:
        if watch:
            console.print("[dim]Watching for status changes (Ctrl+C to stop)...[/dim]")
            while True:
                console.clear()
                status = fetch_and_display()
                if status in ("ready", "error"):
                    console.print(f"\n[dim]Final status reached: {status}[/dim]")
                    break
                time.sleep(2)
        else:
            fetch_and_display()

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Repository not found[/red]")
        else:
            console.print(f"[red]Error: {e}[/red]")
    except KeyboardInterrupt:
        console.print("\n[dim]Stopped watching.[/dim]")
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
    """Start ingestion for a repository (full stack mode with Temporal)."""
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


@repos.command("sync")
@click.argument("repo_id")
@click.pass_context
def sync_repo(ctx, repo_id: str):
    """Re-index a repository (dev assistant mode).

    This fetches the latest commits and rebuilds the index.
    Use this in dev-assist mode instead of 'ingest'.
    """
    api_url = ctx.obj["api_url"]

    try:
        with console.status("Starting sync..."):
            response = httpx.post(f"{api_url}/repos/{repo_id}/sync", timeout=30.0)
            response.raise_for_status()
            data = response.json()

        console.print(f"[green]Sync started![/green]")
        console.print(f"  Repository: {repo_id}")
        console.print(f"\nCheck status with: chronoforge repos show {repo_id}")

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Repository not found: {repo_id}[/red]")
        else:
            error = e.response.json().get("detail", str(e))
            console.print(f"[red]Error: {error}[/red]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
