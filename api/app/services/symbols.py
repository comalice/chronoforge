"""Symbol extraction and querying service."""

import subprocess
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.db.models import SymbolModel
from app.services.treesitter import treesitter_service, Symbol


def _to_uuid(val: str | UUID) -> UUID:
    """Convert string or UUID to UUID."""
    return UUID(val) if isinstance(val, str) else val


async def extract_and_store_symbols(
    db: AsyncSession,
    repo_id: str | UUID,
    git_path: str,
    commit: str,
) -> dict:
    """
    Extract symbols from all code files and store in PostgreSQL.

    Returns stats about extraction.
    """
    repo_id = _to_uuid(repo_id)

    # Get list of files at commit
    result = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", commit],
        cwd=git_path,
        capture_output=True,
        text=True,
        check=True,
    )
    files = [f for f in result.stdout.strip().split("\n") if f]

    symbols_to_insert = []
    files_processed = 0
    files_skipped = 0

    for file_path in files:
        # Check if we can parse this file type
        language = treesitter_service.get_language_for_file(file_path)
        if not language:
            files_skipped += 1
            continue

        # Get file content
        try:
            content_result = subprocess.run(
                ["git", "show", f"{commit}:{file_path}"],
                cwd=git_path,
                capture_output=True,
                text=True,
                check=True,
            )
            content = content_result.stdout
        except subprocess.CalledProcessError:
            files_skipped += 1
            continue

        # Extract symbols
        try:
            file_symbols = treesitter_service.extract_symbols(content, language)
        except Exception:
            files_skipped += 1
            continue

        # Flatten symbols (including children) into rows
        def flatten_symbols(syms: list[Symbol], parent_path: str = ""):
            for sym in syms:
                symbols_to_insert.append({
                    "repo_id": repo_id,
                    "commit_hash": commit,
                    "name": sym.name,
                    "qualified_name": sym.qualified_name,
                    "kind": sym.kind,
                    "file_path": file_path,
                    "start_line": sym.start_line,
                    "end_line": sym.end_line,
                    "signature": sym.signature,
                })
                if sym.children:
                    flatten_symbols(sym.children)

        flatten_symbols(file_symbols)
        files_processed += 1

    # Delete old symbols for this repo/commit
    await db.execute(
        delete(SymbolModel).where(
            (SymbolModel.repo_id == repo_id) & (SymbolModel.commit_hash == commit)
        )
    )

    # Bulk insert new symbols
    if symbols_to_insert:
        stmt = insert(SymbolModel).values(symbols_to_insert)
        stmt = stmt.on_conflict_do_nothing()  # Skip duplicates
        await db.execute(stmt)

    await db.commit()

    return {
        "symbols_extracted": len(symbols_to_insert),
        "files_processed": files_processed,
        "files_skipped": files_skipped,
    }


async def find_symbol(
    db: AsyncSession,
    repo_id: str | UUID,
    commit: str,
    name: str,
    file_hint: str | None = None,
    kind_filter: str | None = None,
) -> SymbolModel | None:
    """Find a symbol by name."""
    repo_id = _to_uuid(repo_id)
    query = select(SymbolModel).where(
        (SymbolModel.repo_id == repo_id)
        & (SymbolModel.commit_hash == commit)
        & (SymbolModel.name == name)
    )

    if file_hint:
        query = query.where(SymbolModel.file_path == file_hint)

    if kind_filter:
        query = query.where(SymbolModel.kind == kind_filter)

    result = await db.execute(query.limit(1))
    return result.scalar_one_or_none()


async def find_symbols_by_name(
    db: AsyncSession,
    repo_id: str | UUID,
    commit: str,
    name: str,
    limit: int = 10,
) -> list[SymbolModel]:
    """Find all symbols matching a name (may return multiple)."""
    repo_id = _to_uuid(repo_id)
    query = select(SymbolModel).where(
        (SymbolModel.repo_id == repo_id)
        & (SymbolModel.commit_hash == commit)
        & (SymbolModel.name == name)
    ).limit(limit)

    result = await db.execute(query)
    return list(result.scalars().all())


async def find_symbols_in_file(
    db: AsyncSession,
    repo_id: str | UUID,
    commit: str,
    file_path: str,
) -> list[SymbolModel]:
    """Get all symbols defined in a file."""
    repo_id = _to_uuid(repo_id)
    query = select(SymbolModel).where(
        (SymbolModel.repo_id == repo_id)
        & (SymbolModel.commit_hash == commit)
        & (SymbolModel.file_path == file_path)
    ).order_by(SymbolModel.start_line)

    result = await db.execute(query)
    return list(result.scalars().all())


async def search_symbols(
    db: AsyncSession,
    repo_id: str | UUID,
    commit: str,
    pattern: str,
    limit: int = 20,
) -> list[SymbolModel]:
    """Search symbols by name pattern (prefix match)."""
    repo_id = _to_uuid(repo_id)
    query = select(SymbolModel).where(
        (SymbolModel.repo_id == repo_id)
        & (SymbolModel.commit_hash == commit)
        & (SymbolModel.name.ilike(f"{pattern}%"))
    ).limit(limit)

    result = await db.execute(query)
    return list(result.scalars().all())


async def find_callers(
    db: AsyncSession,
    repo_id: str | UUID,
    commit: str,
    symbol_name: str,
    git_path: str,
) -> list[dict]:
    """
    Find functions that call a given symbol.

    Uses grep as a simple heuristic (not perfect but fast).
    """
    repo_id = _to_uuid(repo_id)
    callers = []

    try:
        # Use git grep to find references
        result = subprocess.run(
            ["git", "grep", "-n", f"{symbol_name}(", commit],
            cwd=git_path,
            capture_output=True,
            text=True,
        )

        for line in result.stdout.strip().split("\n"):
            if not line:
                continue
            # Format: commit:file:line:content
            parts = line.split(":", 3)
            if len(parts) >= 3:
                file_path = parts[1]
                line_num = int(parts[2])

                # Try to find which function this line is in
                # by looking up symbols in the file
                file_symbols = await find_symbols_in_file(db, repo_id, commit, file_path)
                for sym in file_symbols:
                    if sym.start_line <= line_num <= sym.end_line:
                        callers.append({
                            "name": sym.name,
                            "qualified_name": sym.qualified_name,
                            "file": file_path,
                            "line": line_num,
                        })
                        break
    except Exception:
        pass

    return callers
