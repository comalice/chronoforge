"""Qdrant vector database service."""

from datetime import datetime
from typing import Any
from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.config import settings


# Global client (initialized on startup)
qdrant_client: QdrantClient | None = None


async def init_qdrant() -> None:
    """Initialize Qdrant client."""
    global qdrant_client
    qdrant_client = QdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key,
    )


async def close_qdrant() -> None:
    """Close Qdrant client."""
    global qdrant_client
    if qdrant_client:
        qdrant_client.close()
        qdrant_client = None


def get_qdrant() -> QdrantClient:
    """Get Qdrant client instance."""
    if qdrant_client is None:
        raise RuntimeError("Qdrant not initialized")
    return qdrant_client


def get_collection_name(owner: str, name: str) -> str:
    """Generate collection name for a repository."""
    return f"{owner}_{name}_context"


async def create_collection_if_not_exists(
    owner: str,
    name: str,
    vector_size: int = 4096,  # NV-Embed-v2 default
) -> str:
    """Create a Qdrant collection for a repository if it doesn't exist."""
    client = get_qdrant()
    collection_name = get_collection_name(owner, name)

    collections = client.get_collections()
    existing_names = [c.name for c in collections.collections]

    if collection_name not in existing_names:
        client.create_collection(
            collection_name=collection_name,
            vectors_config=qmodels.VectorParams(
                size=vector_size,
                distance=qmodels.Distance.COSINE,
            ),
            # Payload indexes for efficient filtering
            optimizers_config=qmodels.OptimizersConfigDiff(
                indexing_threshold=10000,
            ),
        )

        # Create payload indexes for time-travel filtering
        client.create_payload_index(
            collection_name=collection_name,
            field_name="occurred_at",
            field_schema=qmodels.PayloadSchemaType.DATETIME,
        )
        client.create_payload_index(
            collection_name=collection_name,
            field_name="source_type",
            field_schema=qmodels.PayloadSchemaType.KEYWORD,
        )
        client.create_payload_index(
            collection_name=collection_name,
            field_name="repo_id",
            field_schema=qmodels.PayloadSchemaType.KEYWORD,
        )

    return collection_name


async def search_with_cutoff(
    collection_name: str,
    query_vector: list[float],
    cutoff: datetime | None = None,
    source_types: list[str] | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """
    Search vectors with optional time-travel cutoff.

    This is the core "time machine" search - it only returns results
    that existed before the cutoff timestamp.
    """
    client = get_qdrant()

    # Build filter conditions
    must_conditions = []

    if cutoff:
        must_conditions.append(
            qmodels.FieldCondition(
                key="occurred_at",
                range=qmodels.DatetimeRange(lt=cutoff),
            )
        )

    if source_types:
        must_conditions.append(
            qmodels.FieldCondition(
                key="source_type",
                match=qmodels.MatchAny(any=source_types),
            )
        )

    query_filter = qmodels.Filter(must=must_conditions) if must_conditions else None

    results = client.search(
        collection_name=collection_name,
        query_vector=query_vector,
        query_filter=query_filter,
        limit=limit,
        with_payload=True,
    )

    return [
        {
            "id": str(r.id),
            "score": r.score,
            **r.payload,
        }
        for r in results
    ]


async def upsert_points(
    collection_name: str,
    points: list[dict[str, Any]],
) -> None:
    """Upsert points to a collection."""
    client = get_qdrant()

    qdrant_points = [
        qmodels.PointStruct(
            id=p["id"],
            vector=p["vector"],
            payload={k: v for k, v in p.items() if k not in ("id", "vector")},
        )
        for p in points
    ]

    client.upsert(
        collection_name=collection_name,
        points=qdrant_points,
    )
