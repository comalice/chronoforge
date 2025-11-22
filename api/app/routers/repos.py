"""Repository endpoints."""

import re
import subprocess
import hashlib
from uuid import UUID
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.repos import RepoCreate, RepoResponse, RepoListResponse
from app.services.database import get_db, async_session_factory
from app.services.qdrant import create_collection_if_not_exists, upsert_points
from app.services.embeddings import get_document_embeddings
from app.services.symbols import extract_and_store_symbols
from app.config import settings
from app.db.models import RepoModel

router = APIRouter()


def parse_github_url(url: str) -> tuple[str, str]:
    """Extract owner and repo name from GitHub URL."""
    # Handle various GitHub URL formats
    patterns = [
        r"github\.com[:/]([^/]+)/([^/\.]+)",  # https or ssh
        r"github\.com/([^/]+)/([^/]+?)(?:\.git)?$",
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1), match.group(2).replace(".git", "")

    raise ValueError(f"Could not parse GitHub URL: {url}")


@router.post("", response_model=RepoResponse, status_code=status.HTTP_201_CREATED)
async def create_repo(
    repo: RepoCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Add a new repository and start indexing in background.
    """
    url_str = str(repo.url)

    try:
        owner, name = parse_github_url(url_str)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Check if repo already exists
    result = await db.execute(
        select(func.count()).where(
            (RepoModel.owner == owner) & (RepoModel.name == name)
        )
    )
    if result.scalar() > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Repository {owner}/{name} already exists",
        )

    # Create repo record
    repo_record = RepoModel(
        url=url_str,
        owner=owner,
        name=name,
        default_branch="main",
        status="pending",
    )
    db.add(repo_record)
    await db.flush()
    await db.commit()
    await db.refresh(repo_record)

    # Queue background indexing
    background_tasks.add_task(
        index_repo_background,
        repo_id=str(repo_record.id),
        url=url_str,
        owner=owner,
        name=name,
    )

    return repo_record


async def index_repo_background(repo_id: str, url: str, owner: str, name: str):
    """Background task to clone and index a repository."""
    async with async_session_factory() as db:
        try:
            # Update status
            await db.execute(
                update(RepoModel).where(RepoModel.id == repo_id).values(status="indexing")
            )
            await db.commit()

            # Clone repository
            git_path = Path(settings.git_cache_dir) / f"{owner}-{name}.git"
            git_path.parent.mkdir(parents=True, exist_ok=True)

            if git_path.exists():
                # Fetch latest
                subprocess.run(
                    ["git", "fetch", "--all"],
                    cwd=str(git_path),
                    check=True,
                    capture_output=True,
                )
            else:
                # Clone as bare repo
                subprocess.run(
                    ["git", "clone", "--bare", url, str(git_path)],
                    check=True,
                    capture_output=True,
                )

            # Get HEAD commit
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=str(git_path),
                capture_output=True,
                text=True,
                check=True,
            )
            commit = result.stdout.strip()

            # Create Qdrant collection
            collection_name = await create_collection_if_not_exists(owner, name)

            # Extract and embed code chunks
            await index_code_chunks(db, repo_id, str(git_path), commit, owner, name)

            # Extract symbols
            await extract_and_store_symbols(db, repo_id, str(git_path), commit)

            # Update repo record
            await db.execute(
                update(RepoModel).where(RepoModel.id == repo_id).values(
                    status="ready",
                    git_path=str(git_path),
                    last_ingested_commit=commit,
                )
            )
            await db.commit()

        except Exception as e:
            await db.execute(
                update(RepoModel).where(RepoModel.id == repo_id).values(
                    status="error",
                )
            )
            await db.commit()
            raise


async def index_code_chunks(
    db: AsyncSession,
    repo_id: str,
    git_path: str,
    commit: str,
    owner: str,
    name: str,
):
    """Extract code chunks, embed them, and store in Qdrant."""
    from app.services.treesitter import treesitter_service
    from datetime import datetime

    # Get list of files
    result = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", commit],
        cwd=git_path,
        capture_output=True,
        text=True,
        check=True,
    )
    files = [f for f in result.stdout.strip().split("\n") if f]

    chunks = []
    for file_path in files:
        language = treesitter_service.get_language_for_file(file_path)
        if not language:
            continue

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
            continue

        # Simple line-based chunking (50 lines with overlap)
        lines = content.split("\n")
        chunk_size = 50
        overlap = 5

        for i in range(0, len(lines), chunk_size - overlap):
            chunk_lines = lines[i:i + chunk_size]
            chunk_content = "\n".join(chunk_lines)

            if len(chunk_content.strip()) < 10:
                continue

            chunk_hash = hashlib.sha256(
                f"{repo_id}:{file_path}:{i}:{chunk_content}".encode()
            ).hexdigest()

            chunks.append({
                "id": chunk_hash,
                "content": chunk_content,
                "file_path": file_path,
                "start_line": i + 1,
                "end_line": i + len(chunk_lines),
                "source_type": "code",
                "repo_id": repo_id,
                "occurred_at": datetime.utcnow().isoformat(),
            })

    # Embed in batches
    if chunks:
        batch_size = 32
        collection_name = f"{owner}_{name}_context"

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            texts = [c["content"][:8000] for c in batch]  # Truncate long content

            embeddings = await get_document_embeddings(texts)

            points = []
            for chunk, embedding in zip(batch, embeddings):
                points.append({
                    "id": chunk["id"],
                    "vector": embedding,
                    **{k: v for k, v in chunk.items() if k != "id"},
                })

            await upsert_points(collection_name, points)


@router.get("", response_model=RepoListResponse)
async def list_repos(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """List all repositories."""
    offset = (page - 1) * page_size

    # Get total count
    count_result = await db.execute(select(func.count(RepoModel.id)))
    total = count_result.scalar()

    # Get repos
    result = await db.execute(
        select(RepoModel)
        .order_by(RepoModel.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    repos = result.scalars().all()

    return RepoListResponse(
        repos=repos,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{repo_id}", response_model=RepoResponse)
async def get_repo(
    repo_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a specific repository."""
    result = await db.execute(select(RepoModel).where(RepoModel.id == repo_id))
    repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    return repo


@router.delete("/{repo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_repo(
    repo_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Delete a repository and all associated data."""
    result = await db.execute(select(RepoModel).where(RepoModel.id == repo_id))
    repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    await db.delete(repo)
    await db.commit()


@router.post("/{repo_id}/sync")
async def sync_repo(
    repo_id: UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Re-index a repository (fetch latest and rebuild index)."""
    result = await db.execute(select(RepoModel).where(RepoModel.id == repo_id))
    repo = result.scalar_one_or_none()

    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # Queue background re-indexing
    background_tasks.add_task(
        index_repo_background,
        repo_id=str(repo.id),
        url=repo.url,
        owner=repo.owner,
        name=repo.name,
    )

    return {"message": "Sync started", "repo_id": str(repo_id)}
