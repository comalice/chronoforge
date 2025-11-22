"""MCP stdio server - bridges stdio MCP protocol to ChronoForge HTTP API.

This allows Claude Desktop, Cursor, and other MCP clients that use
stdio transport to communicate with the ChronoForge API.

Usage:
    chronoforge mcp-serve --repo owner/repo

The server reads JSON-RPC requests from stdin and writes responses to stdout,
translating them to HTTP calls to the ChronoForge API.
"""

import json
import sys
import os
from typing import Any

import click
import httpx

# MCP Protocol version
PROTOCOL_VERSION = "2024-11-05"


def log_error(msg: str):
    """Log to stderr (not stdout, which is for MCP responses)."""
    print(msg, file=sys.stderr)


def send_response(response: dict):
    """Send a JSON-RPC response to stdout."""
    output = json.dumps(response)
    sys.stdout.write(output + "\n")
    sys.stdout.flush()


def send_error(id: Any, code: int, message: str, data: dict | None = None):
    """Send a JSON-RPC error response."""
    error = {"code": code, "message": message}
    if data:
        error["data"] = data
    send_response({"jsonrpc": "2.0", "id": id, "error": error})


def send_result(id: Any, result: Any):
    """Send a JSON-RPC success response."""
    send_response({"jsonrpc": "2.0", "id": id, "result": result})


class MCPServer:
    """Stdio MCP server that proxies to ChronoForge HTTP API."""

    def __init__(self, api_url: str, repo: str):
        self.api_url = api_url.rstrip("/")
        self.repo = repo
        self.client = httpx.Client(timeout=30.0)
        self.initialized = False

        # Cache tool definitions
        self._tools = None

    def get_tools(self) -> list[dict]:
        """Fetch tool definitions from API."""
        if self._tools is None:
            try:
                response = self.client.get(
                    f"{self.api_url}/mcp/tools",
                    headers={"X-Repo-ID": self.repo},
                )
                response.raise_for_status()
                self._tools = response.json().get("tools", [])
            except Exception as e:
                log_error(f"Failed to fetch tools: {e}")
                self._tools = []
        return self._tools

    def call_tool(self, name: str, arguments: dict) -> dict:
        """Call a tool via the HTTP API."""
        try:
            response = self.client.post(
                f"{self.api_url}/mcp/tools/{name}",
                headers={
                    "X-Repo-ID": self.repo,
                    "Content-Type": "application/json",
                },
                json=arguments,
            )
            response.raise_for_status()
            data = response.json()

            if data.get("success"):
                return data.get("result", {})
            else:
                error = data.get("error", {})
                raise Exception(error.get("message", "Tool execution failed"))

        except httpx.HTTPStatusError as e:
            raise Exception(f"HTTP error: {e.response.status_code}")
        except Exception as e:
            raise Exception(str(e))

    def handle_initialize(self, id: Any, params: dict) -> None:
        """Handle initialize request."""
        self.initialized = True

        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {
                "tools": {},
            },
            "serverInfo": {
                "name": "chronoforge",
                "version": "0.1.0",
            },
        }
        send_result(id, result)

    def handle_initialized(self, params: dict) -> None:
        """Handle initialized notification (no response needed)."""
        pass

    def handle_tools_list(self, id: Any, params: dict) -> None:
        """Handle tools/list request."""
        tools = self.get_tools()

        # Convert to MCP format
        mcp_tools = []
        for tool in tools:
            mcp_tools.append({
                "name": tool["name"],
                "description": tool.get("description", ""),
                "inputSchema": tool.get("parameters", {"type": "object", "properties": {}}),
            })

        send_result(id, {"tools": mcp_tools})

    def handle_tools_call(self, id: Any, params: dict) -> None:
        """Handle tools/call request."""
        name = params.get("name")
        arguments = params.get("arguments", {})

        if not name:
            send_error(id, -32602, "Missing tool name")
            return

        try:
            result = self.call_tool(name, arguments)

            # Format result as MCP content
            content = []
            if isinstance(result, dict):
                content.append({
                    "type": "text",
                    "text": json.dumps(result, indent=2),
                })
            else:
                content.append({
                    "type": "text",
                    "text": str(result),
                })

            send_result(id, {"content": content})

        except Exception as e:
            send_error(id, -32000, str(e))

    def handle_request(self, request: dict) -> None:
        """Handle a JSON-RPC request."""
        method = request.get("method")
        id = request.get("id")
        params = request.get("params", {})

        # Notifications (no id) don't get responses
        is_notification = id is None

        try:
            if method == "initialize":
                self.handle_initialize(id, params)
            elif method == "initialized":
                self.handle_initialized(params)
            elif method == "tools/list":
                self.handle_tools_list(id, params)
            elif method == "tools/call":
                self.handle_tools_call(id, params)
            elif method == "ping":
                send_result(id, {})
            else:
                if not is_notification:
                    send_error(id, -32601, f"Method not found: {method}")
        except Exception as e:
            if not is_notification:
                send_error(id, -32000, str(e))

    def run(self):
        """Main server loop - read from stdin, write to stdout."""
        log_error(f"ChronoForge MCP server starting (repo: {self.repo})")
        log_error(f"API URL: {self.api_url}")

        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue

            try:
                request = json.loads(line)
                self.handle_request(request)
            except json.JSONDecodeError as e:
                send_error(None, -32700, f"Parse error: {e}")
            except Exception as e:
                log_error(f"Error handling request: {e}")
                send_error(None, -32000, str(e))


@click.command("mcp-serve")
@click.option("--repo", "-r", required=True, help="Repository (owner/name or ID)")
@click.option("--api-url", envvar="CHRONOFORGE_API_URL", default="http://localhost:8001", help="API base URL")
def mcp_serve(repo: str, api_url: str):
    """Run as an MCP stdio server.

    This command bridges the MCP stdio protocol to the ChronoForge HTTP API,
    allowing Claude Desktop, Cursor, and other MCP clients to use ChronoForge tools.

    Example Claude Desktop config:

    \b
    {
      "mcpServers": {
        "chronoforge": {
          "command": "chronoforge",
          "args": ["mcp-serve", "--repo", "owner/repo"]
        }
      }
    }
    """
    server = MCPServer(api_url, repo)
    try:
        server.run()
    except KeyboardInterrupt:
        log_error("Server stopped")
    except Exception as e:
        log_error(f"Server error: {e}")
        sys.exit(1)
