"""Git-related activities."""

import os
import re
import subprocess
from pathlib import Path

from temporalio import activity

from workers.config import settings


@activity.defn
async def clone_repository(repo_id: str, repo_url: str) -> dict:
    """
    Clone a repository to the local cache.

    Returns:
        dict with git_path and default_branch
    """
    activity.logger.info(f"Cloning repository: {repo_url}")

    # Create cache directory
    cache_dir = Path(settings.git_cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Determine repo path
    repo_path = cache_dir / repo_id

    if repo_path.exists():
        # Update existing clone
        activity.logger.info(f"Updating existing clone at {repo_path}")
        subprocess.run(
            ["git", "fetch", "--all"],
            cwd=repo_path,
            check=True,
            capture_output=True,
        )
    else:
        # Fresh clone (bare repo for efficiency)
        activity.logger.info(f"Cloning to {repo_path}")
        subprocess.run(
            ["git", "clone", "--bare", repo_url, str(repo_path)],
            check=True,
            capture_output=True,
        )

    # Detect default branch
    result = subprocess.run(
        ["git", "symbolic-ref", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    )

    default_branch = "main"
    if result.returncode == 0:
        # refs/heads/main -> main
        default_branch = result.stdout.strip().replace("refs/heads/", "")

    return {
        "git_path": str(repo_path),
        "default_branch": default_branch,
    }


@activity.defn
async def detect_default_branch(git_path: str) -> dict:
    """
    Detect the default branch of a repository.
    """
    activity.logger.info(f"Detecting default branch for {git_path}")

    result = subprocess.run(
        ["git", "symbolic-ref", "HEAD"],
        cwd=git_path,
        capture_output=True,
        text=True,
    )

    default_branch = "main"
    if result.returncode == 0:
        default_branch = result.stdout.strip().replace("refs/heads/", "")
    else:
        # Try common branches
        for branch in ["main", "master", "develop"]:
            check = subprocess.run(
                ["git", "rev-parse", "--verify", f"refs/heads/{branch}"],
                cwd=git_path,
                capture_output=True,
            )
            if check.returncode == 0:
                default_branch = branch
                break

    return {"default_branch": default_branch}


@activity.defn
async def find_fix_commits(repo_id: str) -> list[dict]:
    """
    Find commits that look like bug fixes.

    Searches git history for commits with messages containing
    "fix", "resolve", "close", "bug", etc.
    """
    git_path = Path(settings.git_cache_dir) / repo_id

    if not git_path.exists():
        raise ValueError(f"Repository not found: {git_path}")

    activity.logger.info(f"Finding fix commits in {git_path}")

    # Search for fix commits
    result = subprocess.run(
        [
            "git",
            "log",
            "--grep=fix",
            "--grep=resolve",
            "--grep=bug",
            "--grep=close",
            "-i",
            "--all",
            "--no-merges",
            "--format=%H|%P|%aI|%s",
            "-n",
            "500",  # Limit to 500 most recent
        ],
        cwd=git_path,
        capture_output=True,
        text=True,
        check=True,
    )

    candidates = []
    fix_patterns = [
        r"fix(?:es|ed)?[:\s]",
        r"resolve[sd]?[:\s]",
        r"close[sd]?[:\s]",
        r"bug[:\s]",
        r"#\d+",  # Issue reference
    ]
    combined_pattern = re.compile("|".join(fix_patterns), re.IGNORECASE)

    for line in result.stdout.strip().split("\n"):
        if not line:
            continue

        parts = line.split("|", 3)
        if len(parts) < 4:
            continue

        commit_hash, parent_hash, author_date, message = parts

        # Must have a parent (not initial commit)
        if not parent_hash:
            continue

        # Check if message matches fix patterns
        if not combined_pattern.search(message):
            continue

        # Extract issue numbers if present
        issue_match = re.search(r"#(\d+)", message)
        issue_number = int(issue_match.group(1)) if issue_match else None

        candidates.append(
            {
                "fix_commit": commit_hash,
                "pre_fix_commit": parent_hash.split()[0],  # First parent
                "merged_at": author_date,
                "commit_message": message,
                "issue_number": issue_number,
            }
        )

    activity.logger.info(f"Found {len(candidates)} fix commit candidates")
    return candidates
