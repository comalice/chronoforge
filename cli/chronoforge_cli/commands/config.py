"""Configuration management commands."""

import json
import os
import sys
from pathlib import Path

import click
import httpx
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax

console = Console()


@click.group()
def config():
    """Configuration and setup commands."""
    pass


@config.command("show")
@click.pass_context
def show_config(ctx):
    """Show current configuration."""
    api_url = ctx.obj["api_url"]

    console.print("\n[bold]ChronoForge Configuration[/bold]\n")

    # Environment
    console.print("[cyan]Environment:[/cyan]")
    console.print(f"  API URL: {api_url}")
    console.print(f"  CHRONOFORGE_API_URL: {os.environ.get('CHRONOFORGE_API_URL', '(not set)')}")

    # Check API status
    console.print("\n[cyan]API Status:[/cyan]")
    try:
        response = httpx.get(f"{api_url}/health", timeout=5.0)
        if response.status_code == 200:
            console.print(f"  [green]✓ API is running at {api_url}[/green]")
        else:
            console.print(f"  [yellow]⚠ API returned status {response.status_code}[/yellow]")
    except Exception as e:
        console.print(f"  [red]✗ API not reachable: {e}[/red]")

    # List repos
    console.print("\n[cyan]Indexed Repositories:[/cyan]")
    try:
        response = httpx.get(f"{api_url}/repos", params={"page_size": 10}, timeout=5.0)
        if response.status_code == 200:
            data = response.json()
            repos = data.get("repos", [])
            if repos:
                for repo in repos:
                    status_color = "green" if repo.get("status") == "ready" else "yellow"
                    console.print(
                        f"  [{status_color}]●[/{status_color}] {repo['owner']}/{repo['name']} "
                        f"({repo.get('status', 'unknown')})"
                    )
            else:
                console.print("  (no repositories indexed)")
                console.print("  Add one with: chronoforge repos add <github-url>")
        else:
            console.print("  [dim](could not fetch repos)[/dim]")
    except Exception:
        console.print("  [dim](API not available)[/dim]")

    console.print()


@config.command("env")
@click.option("--output", "-o", type=click.Path(), help="Write to file instead of stdout")
def show_env(output):
    """Show example .env configuration."""
    env_example = """\
# ChronoForge Environment Configuration
# Copy this to .env in the project root

# API Settings
CHRONOFORGE_API_URL=http://localhost:8001

# Database (for full stack mode)
DATABASE_URL=postgresql+asyncpg://chronoforge:chronoforge@localhost:5432/chronoforge

# Qdrant Vector Database
QDRANT_URL=http://localhost:6333

# Text Embeddings Inference
TEI_URL=http://localhost:8081

# GitHub Token (required for private repos and higher rate limits)
# Get one at: https://github.com/settings/tokens
GITHUB_TOKEN=ghp_your_token_here

# Optional: Temporal (for full evaluation mode)
TEMPORAL_ADDRESS=localhost:7233

# Optional: LakeFS (for full evaluation mode)
LAKEFS_ENDPOINT=http://localhost:8000
LAKEFS_ACCESS_KEY=AKIAIOSFOLQUICKSTART
LAKEFS_SECRET_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
"""

    if output:
        Path(output).write_text(env_example)
        console.print(f"[green]Wrote .env example to {output}[/green]")
    else:
        console.print("\n[bold]Example .env file:[/bold]\n")
        syntax = Syntax(env_example, "bash", theme="monokai", line_numbers=False)
        console.print(syntax)


@config.command("mcp")
@click.option(
    "--client",
    type=click.Choice(["claude-code", "claude-desktop", "cursor", "http"]),
    default="claude-code",
    help="Target MCP client",
)
@click.option("--repo", "-r", help="Repository (owner/name or ID)")
@click.option("--copy", is_flag=True, help="Copy config to clipboard")
@click.pass_context
def show_mcp_config(ctx, client: str, repo: str, copy: bool):
    """Show MCP configuration for different clients."""
    api_url = ctx.obj["api_url"]

    # Try to get repos if none specified
    if not repo:
        try:
            response = httpx.get(f"{api_url}/repos", params={"page_size": 1}, timeout=5.0)
            if response.status_code == 200:
                repos = response.json().get("repos", [])
                if repos:
                    repo = f"{repos[0]['owner']}/{repos[0]['name']}"
        except Exception:
            pass

    repo = repo or "owner/repo"

    console.print(f"\n[bold]MCP Configuration for {client}[/bold]\n")

    if client == "claude-code":
        _show_claude_code_config(api_url, repo)
    elif client == "claude-desktop":
        _show_claude_desktop_config(api_url, repo)
    elif client == "cursor":
        _show_cursor_config(api_url, repo)
    elif client == "http":
        _show_http_config(api_url, repo)


def _show_claude_code_config(api_url: str, repo: str):
    """Show Claude Code MCP configuration."""
    console.print("[cyan]Claude Code uses HTTP MCP endpoints directly.[/cyan]\n")

    config = {
        "mcpServers": {
            "chronoforge": {
                "type": "http",
                "url": f"{api_url}/mcp",
                "headers": {
                    "X-Repo-ID": repo
                }
            }
        }
    }

    console.print("Add to your Claude Code settings:\n")
    syntax = Syntax(json.dumps(config, indent=2), "json", theme="monokai")
    console.print(syntax)

    console.print("\n[dim]Or use the MCP tools directly via HTTP:[/dim]")
    console.print(f"  GET  {api_url}/mcp/tools           # List available tools")
    console.print(f"  POST {api_url}/mcp/tools/{{name}}    # Call a tool")
    console.print(f"       Header: X-Repo-ID: {repo}")


def _show_claude_desktop_config(api_url: str, repo: str):
    """Show Claude Desktop MCP configuration."""
    console.print("[cyan]Claude Desktop uses stdio transport.[/cyan]")
    console.print("Run chronoforge as a stdio MCP server:\n")

    config = {
        "mcpServers": {
            "chronoforge": {
                "command": "chronoforge",
                "args": ["mcp-serve", "--repo", repo],
                "env": {
                    "CHRONOFORGE_API_URL": api_url
                }
            }
        }
    }

    console.print("Add to ~/Library/Application Support/Claude/claude_desktop_config.json:\n")
    syntax = Syntax(json.dumps(config, indent=2), "json", theme="monokai")
    console.print(syntax)

    console.print("\n[dim]Note: Ensure 'chronoforge' CLI is in your PATH.[/dim]")
    console.print("[dim]Install with: pip install -e ./cli[/dim]")


def _show_cursor_config(api_url: str, repo: str):
    """Show Cursor MCP configuration."""
    console.print("[cyan]Cursor uses stdio transport (similar to Claude Desktop).[/cyan]\n")

    config = {
        "mcpServers": {
            "chronoforge": {
                "command": "chronoforge",
                "args": ["mcp-serve", "--repo", repo],
                "env": {
                    "CHRONOFORGE_API_URL": api_url
                }
            }
        }
    }

    console.print("Add to your Cursor MCP settings:\n")
    syntax = Syntax(json.dumps(config, indent=2), "json", theme="monokai")
    console.print(syntax)


def _show_http_config(api_url: str, repo: str):
    """Show raw HTTP endpoint configuration."""
    console.print("[cyan]Direct HTTP API access:[/cyan]\n")

    console.print(f"[bold]Base URL:[/bold] {api_url}/mcp\n")

    console.print("[bold]Endpoints:[/bold]")
    console.print(f"  GET  {api_url}/mcp/tools")
    console.print(f"  POST {api_url}/mcp/tools/{{tool_name}}")
    console.print(f"  GET  {api_url}/mcp/context\n")

    console.print("[bold]Required Headers:[/bold]")
    console.print(f"  X-Repo-ID: {repo}")
    console.print("  Content-Type: application/json\n")

    console.print("[bold]Example - Search:[/bold]")
    example = f"""\
curl -X POST {api_url}/mcp/tools/search \\
  -H "Content-Type: application/json" \\
  -H "X-Repo-ID: {repo}" \\
  -d '{{"query": "error handling"}}'
"""
    syntax = Syntax(example, "bash", theme="monokai")
    console.print(syntax)

    console.print("\n[bold]Available Tools:[/bold]")
    tools = [
        ("search", "Semantic search across code, issues, PRs"),
        ("read", "Read file content"),
        ("list", "List directory contents"),
        ("log", "View git commit history"),
        ("diff", "Show commit diff"),
        ("symbol", "Find symbol definition and relationships"),
        ("outline", "Get file structure overview"),
        ("issue", "Get GitHub issue/PR details"),
    ]
    for name, desc in tools:
        console.print(f"  [green]{name:10}[/green] {desc}")


@config.command("init")
@click.pass_context
def init_config(ctx):
    """Interactive quickstart wizard."""
    api_url = ctx.obj["api_url"]

    console.print("\n[bold]ChronoForge Quickstart[/bold]\n")

    # Step 1: Check API
    console.print("[cyan]Step 1: Checking API connection...[/cyan]")
    try:
        response = httpx.get(f"{api_url}/health", timeout=5.0)
        if response.status_code == 200:
            console.print(f"  [green]✓ API is running at {api_url}[/green]\n")
        else:
            console.print(f"  [red]✗ API returned status {response.status_code}[/red]")
            console.print("  Start the API with: [bold]make dev-assist[/bold]\n")
            return
    except Exception as e:
        console.print(f"  [red]✗ Cannot connect to API: {e}[/red]")
        console.print("  Start the API with: [bold]make dev-assist[/bold]\n")
        return

    # Step 2: Check for repos
    console.print("[cyan]Step 2: Checking indexed repositories...[/cyan]")
    try:
        response = httpx.get(f"{api_url}/repos", params={"page_size": 10}, timeout=5.0)
        repos = response.json().get("repos", []) if response.status_code == 200 else []

        if repos:
            console.print(f"  [green]✓ Found {len(repos)} indexed repositories:[/green]")
            for repo in repos:
                status = repo.get("status", "unknown")
                status_color = "green" if status == "ready" else "yellow"
                console.print(f"    [{status_color}]●[/{status_color}] {repo['owner']}/{repo['name']} ({status})")
            console.print()
        else:
            console.print("  [yellow]No repositories indexed yet.[/yellow]")
            if click.confirm("  Would you like to add a repository now?"):
                url = click.prompt("  Enter GitHub repository URL")
                try:
                    with console.status("Adding repository..."):
                        response = httpx.post(f"{api_url}/repos", json={"url": url}, timeout=30.0)
                        response.raise_for_status()
                        data = response.json()
                    console.print(f"  [green]✓ Added {data['owner']}/{data['name']}[/green]")
                    console.print("  [dim]Indexing started in background. Check status with:[/dim]")
                    console.print(f"  [dim]chronoforge repos show {data['id'][:8]}[/dim]\n")
                    repos = [data]
                except Exception as e:
                    console.print(f"  [red]Error adding repository: {e}[/red]\n")
                    return
            else:
                console.print()
                return

    except Exception as e:
        console.print(f"  [red]Error checking repositories: {e}[/red]\n")
        return

    # Step 3: Show MCP config
    if repos:
        repo = f"{repos[0]['owner']}/{repos[0]['name']}"
        console.print("[cyan]Step 3: MCP Configuration[/cyan]")
        console.print("  Choose your MCP client:\n")
        console.print("  1. Claude Code (HTTP)")
        console.print("  2. Claude Desktop (stdio)")
        console.print("  3. Cursor (stdio)")
        console.print("  4. Show all options")

        choice = click.prompt("  Select", type=int, default=1)

        console.print()
        if choice == 1:
            _show_claude_code_config(api_url, repo)
        elif choice == 2:
            _show_claude_desktop_config(api_url, repo)
        elif choice == 3:
            _show_cursor_config(api_url, repo)
        else:
            _show_http_config(api_url, repo)

    console.print("\n[green]Setup complete![/green]")
    console.print("Run [bold]chronoforge config show[/bold] to see current configuration.\n")
