"""ChronoForge CLI main entry point."""

import click
from rich.console import Console

from chronoforge_cli.commands import repos, benchmarks, jobs, search, config
from chronoforge_cli.commands.mcp_serve import mcp_serve

console = Console()


@click.group()
@click.version_option(version="0.1.0", prog_name="ChronoForge CLI")
@click.option("--api-url", envvar="CHRONOFORGE_API_URL", default="http://localhost:8001", help="API base URL")
@click.pass_context
def cli(ctx, api_url: str):
    """ChronoForge CLI - Time-travel-capable knowledge lake for AI coding agents."""
    ctx.ensure_object(dict)
    ctx.obj["api_url"] = api_url


# Register command groups
cli.add_command(repos.repos)
cli.add_command(benchmarks.benchmarks)
cli.add_command(jobs.jobs)
cli.add_command(search.search)
cli.add_command(config.config)

# Register standalone commands
cli.add_command(mcp_serve)


@cli.command()
@click.pass_context
def status(ctx):
    """Check ChronoForge API status."""
    import httpx

    api_url = ctx.obj["api_url"]

    try:
        response = httpx.get(f"{api_url}/health/ready", timeout=5.0)
        data = response.json()

        if data.get("status") == "ready":
            console.print("[green]ChronoForge API is ready[/green]")
        else:
            console.print("[yellow]ChronoForge API is degraded[/yellow]")

        console.print("\nService Status:")
        for service, status in data.get("checks", {}).items():
            if isinstance(status, bool):
                color = "green" if status else "red"
                console.print(f"  {service}: [{color}]{status}[/{color}]")
            else:
                console.print(f"  {service}: {status}")

    except Exception as e:
        console.print(f"[red]Failed to connect to API: {e}[/red]")


if __name__ == "__main__":
    cli()
