"""Embedding and code chunking activities."""

import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import httpx
from temporalio import activity

from workers.config import settings


@activity.defn
async def chunk_and_embed_code(
    repo_id: str,
    git_path: str | None,
    commit: str = "HEAD",
) -> dict:
    """
    Chunk code files and generate embeddings.

    Uses tree-sitter for AST-aware chunking and TEI for embeddings.
    """
    # Use cached path if not provided
    if git_path is None:
        git_path = str(Path(settings.git_cache_dir) / repo_id)

    activity.logger.info(f"Chunking code at {commit} from {git_path}")

    # Get list of files at commit
    result = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", commit],
        cwd=git_path,
        capture_output=True,
        text=True,
        check=True,
    )

    files = result.stdout.strip().split("\n")

    # Filter to code files
    code_extensions = {
        ".py",
        ".js",
        ".ts",
        ".jsx",
        ".tsx",
        ".go",
        ".rs",
        ".java",
        ".c",
        ".cpp",
        ".h",
        ".hpp",
        ".rb",
        ".php",
    }

    code_files = [f for f in files if Path(f).suffix in code_extensions]
    activity.logger.info(f"Found {len(code_files)} code files")

    chunks = []

    for file_path in code_files:
        # Heartbeat to prevent timeout
        activity.heartbeat()

        try:
            # Get file content
            content_result = subprocess.run(
                ["git", "show", f"{commit}:{file_path}"],
                cwd=git_path,
                capture_output=True,
                text=True,
            )

            if content_result.returncode != 0:
                continue

            content = content_result.stdout

            # Simple chunking (TODO: use tree-sitter for AST-aware chunking)
            file_chunks = simple_chunk_code(file_path, content)

            for chunk in file_chunks:
                # Generate deterministic chunk hash
                chunk_hash = hashlib.sha256(
                    f"{repo_id}:{file_path}:{chunk['start_line']}:{chunk['content']}".encode()
                ).hexdigest()

                chunks.append(
                    {
                        "chunk_hash": chunk_hash,
                        "file_path": file_path,
                        "start_line": chunk["start_line"],
                        "end_line": chunk["end_line"],
                        "content": chunk["content"],
                        "source_type": "code",
                        "occurred_at": datetime.now(timezone.utc).isoformat(),
                    }
                )

        except Exception as e:
            activity.logger.warning(f"Failed to process {file_path}: {e}")

    activity.logger.info(f"Generated {len(chunks)} code chunks")

    # Generate embeddings in batches
    if chunks:
        await embed_chunks(chunks)

    return {"chunk_count": len(chunks)}


def simple_chunk_code(file_path: str, content: str, max_lines: int = 50) -> list[dict]:
    """
    Simple line-based code chunking.

    TODO: Replace with tree-sitter AST-aware chunking.
    """
    lines = content.split("\n")
    chunks = []

    # Split into chunks of max_lines with some overlap
    overlap = 5
    i = 0

    while i < len(lines):
        end = min(i + max_lines, len(lines))
        chunk_content = "\n".join(lines[i:end])

        if chunk_content.strip():  # Skip empty chunks
            chunks.append(
                {
                    "start_line": i + 1,
                    "end_line": end,
                    "content": chunk_content,
                }
            )

        i += max_lines - overlap

    return chunks


async def embed_chunks(chunks: list[dict], batch_size: int = 32) -> None:
    """
    Generate embeddings for chunks using TEI.
    """
    activity.logger.info(f"Embedding {len(chunks)} chunks")

    async with httpx.AsyncClient(timeout=120.0) as client:
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            texts = [c["content"][:8000] for c in batch]  # Truncate long content

            try:
                response = await client.post(
                    f"{settings.tei_url}/embed",
                    json={
                        "inputs": [f"passage: {t}" for t in texts],
                        "normalize": True,
                        "truncate": True,
                    },
                )

                if response.status_code == 200:
                    embeddings = response.json()
                    for j, embedding in enumerate(embeddings):
                        batch[j]["vector"] = embedding
                else:
                    activity.logger.warning(
                        f"Embedding batch failed: {response.status_code}"
                    )

            except Exception as e:
                activity.logger.warning(f"Embedding batch failed: {e}")

            # Heartbeat
            activity.heartbeat()
