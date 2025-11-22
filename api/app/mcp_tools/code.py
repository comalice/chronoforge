"""Code intelligence MCP tools: symbol, outline."""

import subprocess
from typing import Any

from .base import MCPTool, RepoContext, MCPError, format_code_with_lines
from app.services.treesitter import treesitter_service
from app.services.symbols import find_symbol, find_symbols_by_name, find_symbols_in_file, find_callers


class SymbolTool(MCPTool):
    """Find symbol definition and relationships."""

    name = "symbol"
    description = """Find a symbol's definition and its relationships.
Returns the signature, implementation, what it calls, and what calls it."""

    parameters = {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "Symbol name (function, class, method)",
            },
            "file": {
                "type": "string",
                "description": "Narrow search to specific file",
            },
            "kind": {
                "type": "string",
                "enum": ["function", "method", "class"],
                "description": "Filter by symbol type",
            },
        },
        "required": ["name"],
    }

    async def execute(self, params: dict, ctx: RepoContext, db) -> Any:
        name = params["name"]
        file_hint = params.get("file")
        kind_filter = params.get("kind")

        # Find symbol in database
        symbol = await find_symbol(
            db,
            repo_id=ctx.repo_id,
            commit=ctx.commit,
            name=name,
            file_hint=file_hint,
            kind_filter=kind_filter,
        )

        if not symbol:
            # Check for alternatives
            alternatives = await find_symbols_by_name(db, ctx.repo_id, ctx.commit, name)
            if alternatives:
                return {
                    "found": False,
                    "message": f"Symbol '{name}' not found with given filters",
                    "alternatives": [
                        {
                            "name": s.name,
                            "qualified_name": s.qualified_name,
                            "kind": s.kind,
                            "file": s.file_path,
                            "line": s.start_line,
                        }
                        for s in alternatives
                    ],
                }
            raise MCPError(code=1004, message=f"Symbol not found: {name}")

        # Get file content to extract body
        try:
            result = subprocess.run(
                ["git", "show", f"{ctx.commit}:{symbol.file_path}"],
                cwd=ctx.git_path,
                capture_output=True,
                text=True,
                check=True,
            )
            content = result.stdout
        except subprocess.CalledProcessError:
            raise MCPError(code=1003, message=f"File not found: {symbol.file_path}")

        lines = content.split("\n")
        body_lines = lines[symbol.start_line - 1:symbol.end_line]
        body = "\n".join(body_lines)

        # Get language for parsing
        language = treesitter_service.get_language_for_file(symbol.file_path)

        # Extract calls (on-demand via tree-sitter)
        calls = []
        if language:
            call_sites = treesitter_service.extract_calls(
                content, language, (symbol.start_line, symbol.end_line)
            )
            calls = [{"name": c.name, "line": c.line} for c in call_sites]

        # Find callers (via grep heuristic)
        callers = await find_callers(db, ctx.repo_id, ctx.commit, name, ctx.git_path)

        return {
            "found": True,
            "symbol": {
                "name": symbol.name,
                "qualified_name": symbol.qualified_name,
                "kind": symbol.kind,
                "file_path": symbol.file_path,
                "lines": [symbol.start_line, symbol.end_line],
                "signature": symbol.signature,
                "body": format_code_with_lines(body, symbol.start_line),
                "calls": calls[:20],  # Limit
                "called_by": callers[:20],  # Limit
            },
        }


class OutlineTool(MCPTool):
    """Get file structure overview."""

    name = "outline"
    description = """Get all symbols defined in a file.
Use this to understand file organization before diving into specifics."""

    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "File path",
            },
        },
        "required": ["path"],
    }

    async def execute(self, params: dict, ctx: RepoContext, db) -> Any:
        path = params["path"]

        # Get file content
        try:
            result = subprocess.run(
                ["git", "show", f"{ctx.commit}:{path}"],
                cwd=ctx.git_path,
                capture_output=True,
                text=True,
                check=True,
            )
            content = result.stdout
        except subprocess.CalledProcessError:
            raise MCPError(code=1003, message=f"File not found: {path}")

        language = treesitter_service.get_language_for_file(path)
        if not language:
            return {
                "path": path,
                "language": "unknown",
                "message": "Unsupported file type for parsing",
                "imports": [],
                "symbols": [],
            }

        # Extract imports (on-demand)
        imports = treesitter_service.extract_imports(content, language)

        # Get symbols from database (pre-computed)
        db_symbols = await find_symbols_in_file(db, ctx.repo_id, ctx.commit, path)

        # If no symbols in DB, extract on-demand
        if not db_symbols:
            parsed_symbols = treesitter_service.extract_symbols(content, language)
            symbols = [
                {
                    "name": s.name,
                    "kind": s.kind,
                    "signature": s.signature,
                    "lines": [s.start_line, s.end_line],
                    "children": [
                        {
                            "name": c.name,
                            "kind": c.kind,
                            "signature": c.signature,
                            "lines": [c.start_line, c.end_line],
                        }
                        for c in s.children
                    ] if s.children else [],
                }
                for s in parsed_symbols
            ]
        else:
            # Use pre-computed symbols
            # Group by parent (for methods in classes)
            symbol_map = {}
            top_level = []

            for s in db_symbols:
                sym_dict = {
                    "name": s.name,
                    "kind": s.kind,
                    "signature": s.signature,
                    "lines": [s.start_line, s.end_line],
                    "children": [],
                }

                # Check if this is a method (has . in qualified_name)
                if "." in s.qualified_name:
                    parent_name = s.qualified_name.rsplit(".", 1)[0]
                    if parent_name in symbol_map:
                        symbol_map[parent_name]["children"].append(sym_dict)
                    else:
                        top_level.append(sym_dict)
                else:
                    symbol_map[s.qualified_name] = sym_dict
                    top_level.append(sym_dict)

            symbols = top_level

        return {
            "path": path,
            "language": language,
            "total_lines": len(content.split("\n")),
            "imports": [
                {
                    "module": i.module,
                    "line": i.line,
                    "symbols": i.symbols,
                }
                for i in imports
            ],
            "symbols": symbols,
        }
