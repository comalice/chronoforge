"""Job management commands."""

import click
import httpx
from rich.console import Console

console = Console()


@click.group()
def jobs():
    """Manage workflow jobs."""
    pass


@jobs.command("show")
@click.argument("workflow_id")
@click.pass_context
def show_job(ctx, workflow_id: str):
    """Show job status."""
    api_url = ctx.obj["api_url"]

    try:
        response = httpx.get(f"{api_url}/jobs/{workflow_id}")
        response.raise_for_status()
        job = response.json()

        status_colors = {
            "PENDING": "yellow",
            "RUNNING": "blue",
            "COMPLETED": "green",
            "FAILED": "red",
            "CANCELLED": "dim",
        }

        status = job.get("status", "UNKNOWN")
        color = status_colors.get(status, "white")

        console.print(f"\n[bold]Job: {workflow_id}[/bold]")
        console.print(f"  Type: {job.get('job_type', '-')}")
        console.print(f"  Status: [{color}]{status}[/{color}]")

        if job.get("started_at"):
            console.print(f"  Started: {job['started_at']}")
        if job.get("completed_at"):
            console.print(f"  Completed: {job['completed_at']}")
        if job.get("error_message"):
            console.print(f"  Error: [red]{job['error_message']}[/red]")

    except httpx.HTTPStatusError as e:
        console.print(f"[red]Error: {e.response.text}[/red]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@jobs.command("cancel")
@click.argument("workflow_id")
@click.option("--force", is_flag=True, help="Skip confirmation")
@click.pass_context
def cancel_job(ctx, workflow_id: str, force: bool):
    """Cancel a running job."""
    api_url = ctx.obj["api_url"]

    if not force:
        if not click.confirm(f"Are you sure you want to cancel job {workflow_id}?"):
            console.print("Cancelled.")
            return

    try:
        response = httpx.post(f"{api_url}/jobs/{workflow_id}/cancel")
        response.raise_for_status()
        console.print(f"[green]Job cancelled.[/green]")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@jobs.command("watch")
@click.argument("workflow_id")
@click.pass_context
def watch_job(ctx, workflow_id: str):
    """Watch job status in real-time."""
    import time

    api_url = ctx.obj["api_url"]

    console.print(f"Watching job {workflow_id}... (Ctrl+C to stop)\n")

    try:
        while True:
            response = httpx.get(f"{api_url}/jobs/{workflow_id}")
            response.raise_for_status()
            job = response.json()

            status = job.get("status", "UNKNOWN")

            # Clear line and print status
            console.print(f"\r  Status: {status}", end="")

            if status in ["COMPLETED", "FAILED", "CANCELLED", "TERMINATED"]:
                console.print("\n")

                if status == "COMPLETED":
                    console.print("[green]Job completed successfully![/green]")
                elif status == "FAILED":
                    console.print(f"[red]Job failed: {job.get('error_message', 'Unknown error')}[/red]")
                else:
                    console.print(f"[yellow]Job {status.lower()}[/yellow]")

                break

            time.sleep(2)

    except KeyboardInterrupt:
        console.print("\n\nStopped watching.")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
