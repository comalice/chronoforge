"""GitHub data ingestion activities."""

import hashlib
import os
import re
from datetime import datetime

import httpx
from temporalio import activity

from workers.config import settings


def parse_github_url(url: str) -> tuple[str, str]:
    """Extract owner and repo name from GitHub URL."""
    patterns = [
        r"github\.com[:/]([^/]+)/([^/\.]+)",
        r"github\.com/([^/]+)/([^/]+?)(?:\.git)?$",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1), match.group(2).replace(".git", "")
    raise ValueError(f"Could not parse GitHub URL: {url}")


@activity.defn
async def ingest_github_issues(repo_id: str, repo_url: str | None) -> dict:
    """
    Ingest GitHub issues for a repository.

    Uses GitHub GraphQL API for efficient bulk fetching.
    """
    activity.logger.info(f"Ingesting GitHub issues for repo {repo_id}")

    # TODO: Look up repo_url from DB if not provided
    if repo_url is None:
        # Placeholder - should fetch from DB
        return {"count": 0, "error": "repo_url lookup not implemented"}

    owner, name = parse_github_url(repo_url)

    # Get GitHub token from environment
    github_token = os.environ.get("GITHUB_TOKEN")
    if not github_token:
        activity.logger.warning("GITHUB_TOKEN not set, skipping issue ingestion")
        return {"count": 0, "skipped": True}

    issues = []
    cursor = None

    async with httpx.AsyncClient(timeout=60.0) as client:
        while True:
            # Heartbeat
            activity.heartbeat()

            # GraphQL query for issues
            query = """
            query($owner: String!, $name: String!, $cursor: String) {
                repository(owner: $owner, name: $name) {
                    issues(first: 100, after: $cursor, orderBy: {field: CREATED_AT, direction: DESC}) {
                        pageInfo {
                            hasNextPage
                            endCursor
                        }
                        nodes {
                            number
                            title
                            body
                            state
                            createdAt
                            closedAt
                            url
                            author {
                                login
                            }
                            labels(first: 10) {
                                nodes {
                                    name
                                }
                            }
                            comments(first: 50) {
                                nodes {
                                    body
                                    createdAt
                                    author {
                                        login
                                    }
                                }
                            }
                        }
                    }
                }
            }
            """

            response = await client.post(
                "https://api.github.com/graphql",
                headers={"Authorization": f"Bearer {github_token}"},
                json={
                    "query": query,
                    "variables": {"owner": owner, "name": name, "cursor": cursor},
                },
            )

            if response.status_code != 200:
                activity.logger.error(f"GitHub API error: {response.status_code}")
                break

            data = response.json()

            if "errors" in data:
                activity.logger.error(f"GraphQL errors: {data['errors']}")
                break

            repo_data = data.get("data", {}).get("repository", {})
            issues_data = repo_data.get("issues", {})

            for issue in issues_data.get("nodes", []):
                # Build searchable content
                content = f"Issue #{issue['number']}: {issue['title']}\n\n{issue.get('body', '')}"

                # Add comments
                for comment in issue.get("comments", {}).get("nodes", []):
                    content += f"\n\n---\nComment by {comment.get('author', {}).get('login', 'unknown')}:\n{comment.get('body', '')}"

                chunk_hash = hashlib.sha256(
                    f"{repo_id}:issue:{issue['number']}:{content}".encode()
                ).hexdigest()

                issues.append(
                    {
                        "chunk_hash": chunk_hash,
                        "source_type": "github_issue",
                        "source_id": f"issue-{issue['number']}",
                        "occurred_at": issue["createdAt"],
                        "content": content,
                        "payload": {
                            "number": issue["number"],
                            "title": issue["title"],
                            "state": issue["state"],
                            "url": issue["url"],
                            "labels": [
                                l["name"]
                                for l in issue.get("labels", {}).get("nodes", [])
                            ],
                        },
                    }
                )

            # Check pagination
            page_info = issues_data.get("pageInfo", {})
            if not page_info.get("hasNextPage"):
                break
            cursor = page_info.get("endCursor")

            # Limit to first 1000 issues for now
            if len(issues) >= 1000:
                break

    activity.logger.info(f"Ingested {len(issues)} issues")
    return {"count": len(issues), "issues": issues}


@activity.defn
async def ingest_github_prs(repo_id: str, repo_url: str | None) -> dict:
    """
    Ingest GitHub pull requests for a repository.
    """
    activity.logger.info(f"Ingesting GitHub PRs for repo {repo_id}")

    if repo_url is None:
        return {"count": 0, "error": "repo_url lookup not implemented"}

    owner, name = parse_github_url(repo_url)

    github_token = os.environ.get("GITHUB_TOKEN")
    if not github_token:
        activity.logger.warning("GITHUB_TOKEN not set, skipping PR ingestion")
        return {"count": 0, "skipped": True}

    prs = []
    cursor = None

    async with httpx.AsyncClient(timeout=60.0) as client:
        while True:
            activity.heartbeat()

            query = """
            query($owner: String!, $name: String!, $cursor: String) {
                repository(owner: $owner, name: $name) {
                    pullRequests(first: 100, after: $cursor, orderBy: {field: CREATED_AT, direction: DESC}) {
                        pageInfo {
                            hasNextPage
                            endCursor
                        }
                        nodes {
                            number
                            title
                            body
                            state
                            createdAt
                            mergedAt
                            url
                            author {
                                login
                            }
                            comments(first: 30) {
                                nodes {
                                    body
                                    createdAt
                                }
                            }
                            reviews(first: 20) {
                                nodes {
                                    body
                                    state
                                    createdAt
                                }
                            }
                        }
                    }
                }
            }
            """

            response = await client.post(
                "https://api.github.com/graphql",
                headers={"Authorization": f"Bearer {github_token}"},
                json={
                    "query": query,
                    "variables": {"owner": owner, "name": name, "cursor": cursor},
                },
            )

            if response.status_code != 200:
                break

            data = response.json()
            if "errors" in data:
                break

            prs_data = (
                data.get("data", {}).get("repository", {}).get("pullRequests", {})
            )

            for pr in prs_data.get("nodes", []):
                content = f"PR #{pr['number']}: {pr['title']}\n\n{pr.get('body', '')}"

                for comment in pr.get("comments", {}).get("nodes", []):
                    content += f"\n\n---\nComment:\n{comment.get('body', '')}"

                for review in pr.get("reviews", {}).get("nodes", []):
                    if review.get("body"):
                        content += f"\n\n---\nReview ({review.get('state')}):\n{review.get('body', '')}"

                chunk_hash = hashlib.sha256(
                    f"{repo_id}:pr:{pr['number']}:{content}".encode()
                ).hexdigest()

                prs.append(
                    {
                        "chunk_hash": chunk_hash,
                        "source_type": "github_pr",
                        "source_id": f"pr-{pr['number']}",
                        "occurred_at": pr["createdAt"],
                        "content": content,
                        "payload": {
                            "number": pr["number"],
                            "title": pr["title"],
                            "state": pr["state"],
                            "url": pr["url"],
                            "merged_at": pr.get("mergedAt"),
                        },
                    }
                )

            page_info = prs_data.get("pageInfo", {})
            if not page_info.get("hasNextPage"):
                break
            cursor = page_info.get("endCursor")

            if len(prs) >= 1000:
                break

    activity.logger.info(f"Ingested {len(prs)} PRs")
    return {"count": len(prs), "prs": prs}
