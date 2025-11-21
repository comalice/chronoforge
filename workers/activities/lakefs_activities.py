"""LakeFS-related activities."""

import httpx
from temporalio import activity

from workers.config import settings


@activity.defn
async def create_lakefs_repo(repo_id: str, git_path: str) -> dict:
    """
    Create a LakeFS repository for storing versioned data.

    The git bare repo will be stored in LakeFS main branch,
    and context data in separate branches.
    """
    activity.logger.info(f"Creating LakeFS repo for {repo_id}")

    # Generate repo name (lowercase, alphanumeric + hyphens)
    repo_name = f"repo-{repo_id}".lower()

    async with httpx.AsyncClient(timeout=60.0) as client:
        # Check if repo exists
        response = await client.get(
            f"{settings.lakefs_endpoint}/api/v1/repositories/{repo_name}",
            auth=(settings.lakefs_access_key, settings.lakefs_secret_key),
        )

        if response.status_code == 200:
            activity.logger.info(f"LakeFS repo {repo_name} already exists")
            return {"repo_name": repo_name, "created": False}

        # Create new repo
        response = await client.post(
            f"{settings.lakefs_endpoint}/api/v1/repositories",
            auth=(settings.lakefs_access_key, settings.lakefs_secret_key),
            json={
                "name": repo_name,
                "storage_namespace": f"s3://chronoforge/{repo_name}",
                "default_branch": "main",
            },
        )

        if response.status_code not in (200, 201):
            raise RuntimeError(f"Failed to create LakeFS repo: {response.text}")

        activity.logger.info(f"Created LakeFS repo: {repo_name}")

        # Create context branch
        await client.post(
            f"{settings.lakefs_endpoint}/api/v1/repositories/{repo_name}/branches",
            auth=(settings.lakefs_access_key, settings.lakefs_secret_key),
            json={
                "name": "context/master",
                "source": "main",
            },
        )

        return {"repo_name": repo_name, "created": True}
