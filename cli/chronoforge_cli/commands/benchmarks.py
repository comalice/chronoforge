"""Benchmark management commands."""

import click
import httpx
from rich.console import Console
from rich.table import Table

console = Console()


@click.group()
def benchmarks():
    """Manage benchmarks."""
    pass


@benchmarks.command("list")
@click.option("--repo-id", help="Filter by repository ID")
@click.option("--status", type=click.Choice(["active", "disabled", "invalid"]), help="Filter by status")
@click.option("--limit", default=20, help="Number of benchmarks to show")
@click.pass_context
def list_benchmarks(ctx, repo_id: str | None, status: str | None, limit: int):
    """List benchmarks."""
    api_url = ctx.obj["api_url"]

    params = {"page_size": limit}
    if repo_id:
        params["repo_id"] = repo_id
    if status:
        params["status"] = status

    try:
        response = httpx.get(f"{api_url}/benchmarks", params=params)
        response.raise_for_status()
        data = response.json()

        table = Table(title="Benchmarks")
        table.add_column("ID", style="dim")
        table.add_column("Commit", style="cyan")
        table.add_column("Repo")
        table.add_column("Message")
        table.add_column("Status")
        table.add_column("Evals")

        for b in data.get("benchmarks", []):
            table.add_row(
                b["id"][:8],
                b["fix_commit"][:8],
                f"{b.get('owner', '?')}/{b.get('repo_name', '?')}",
                (b.get("commit_message") or "")[:40],
                b["status"],
                f"{b.get('success_count', 0)}/{b.get('evaluation_count', 0)}",
            )

        console.print(table)
        console.print(f"\nTotal: {data.get('total', 0)} benchmarks")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@benchmarks.command("show")
@click.argument("benchmark_id")
@click.pass_context
def show_benchmark(ctx, benchmark_id: str):
    """Show benchmark details."""
    api_url = ctx.obj["api_url"]

    try:
        response = httpx.get(f"{api_url}/benchmarks/{benchmark_id}")
        response.raise_for_status()
        b = response.json()

        console.print(f"\n[bold]Benchmark: {b['fix_commit'][:12]}[/bold]")
        console.print(f"  Status: {b['status']}")
        console.print(f"  Message: {b.get('commit_message', '-')}")
        console.print(f"\n  Pre-fix commit: {b['pre_fix_commit'][:12]}")
        console.print(f"  Fix commit: {b['fix_commit'][:12]}")
        console.print(f"  Merged at: {b['merged_at']}")

        if b.get("issue_url"):
            console.print(f"  Issue: {b['issue_url']}")

        if b.get("test_command"):
            console.print(f"  Test command: {b['test_command']}")

        if b.get("test_files_changed"):
            console.print(f"\n  Test files changed:")
            for f in b["test_files_changed"]:
                console.print(f"    - {f}")

        if b.get("src_files_changed"):
            console.print(f"\n  Source files changed:")
            for f in b["src_files_changed"]:
                console.print(f"    - {f}")

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            console.print(f"[red]Benchmark not found[/red]")
        else:
            console.print(f"[red]Error: {e}[/red]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@benchmarks.command("extract")
@click.argument("repo_id")
@click.pass_context
def extract_benchmarks(ctx, repo_id: str):
    """Extract benchmarks from a repository."""
    api_url = ctx.obj["api_url"]

    try:
        with console.status("Starting benchmark extraction..."):
            response = httpx.post(f"{api_url}/benchmarks/extract/{repo_id}")
            response.raise_for_status()
            data = response.json()

        console.print(f"[green]Benchmark extraction started![/green]")
        console.print(f"  Workflow ID: {data['workflow_id']}")
        console.print(f"\nTrack progress with: chronoforge jobs show {data['workflow_id']}")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@benchmarks.command("eval")
@click.argument("benchmark_id")
@click.option("--agent", default="claude-3-opus", help="Agent version to use")
@click.pass_context
def evaluate_benchmark(ctx, benchmark_id: str, agent: str):
    """Run an agent evaluation on a benchmark."""
    api_url = ctx.obj["api_url"]

    try:
        with console.status(f"Starting evaluation with {agent}..."):
            response = httpx.post(
                f"{api_url}/benchmarks/{benchmark_id}/evaluate",
                json={"benchmark_id": benchmark_id, "agent_version": agent},
            )
            response.raise_for_status()
            data = response.json()

        console.print(f"[green]Evaluation started![/green]")
        console.print(f"  Workflow ID: {data['workflow_id']}")
        console.print(f"  Agent: {agent}")
        console.print(f"\nTrack progress with: chronoforge jobs show {data['workflow_id']}")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
