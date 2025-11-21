"""Qdrant vector database activities."""

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels
from temporalio import activity

from workers.config import settings


def get_qdrant_client() -> QdrantClient:
    """Get Qdrant client instance."""
    return QdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key,
    )


@activity.defn
async def create_qdrant_collection(repo_id: str) -> dict:
    """
    Create a Qdrant collection for a repository.
    """
    activity.logger.info(f"Creating Qdrant collection for repo {repo_id}")

    # Collection name format: repo-{uuid}_context
    collection_name = f"repo_{repo_id.replace('-', '_')}_context"

    client = get_qdrant_client()

    # Check if collection exists
    collections = client.get_collections()
    existing_names = [c.name for c in collections.collections]

    if collection_name in existing_names:
        activity.logger.info(f"Collection {collection_name} already exists")
        return {"collection_name": collection_name, "created": False}

    # Create collection
    client.create_collection(
        collection_name=collection_name,
        vectors_config=qmodels.VectorParams(
            size=4096,  # NV-Embed-v2 dimension (can be truncated to 1024/512 via MRL)
            distance=qmodels.Distance.COSINE,
        ),
        optimizers_config=qmodels.OptimizersConfigDiff(
            indexing_threshold=10000,
        ),
    )

    # Create payload indexes for efficient filtering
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
        field_name="chunk_hash",
        field_schema=qmodels.PayloadSchemaType.KEYWORD,
    )

    activity.logger.info(f"Created collection: {collection_name}")
    return {"collection_name": collection_name, "created": True}


@activity.defn
async def upsert_vectors(
    collection_name: str,
    points: list[dict],
) -> dict:
    """
    Upsert vectors to a Qdrant collection.
    """
    if not points:
        return {"upserted": 0}

    activity.logger.info(f"Upserting {len(points)} vectors to {collection_name}")

    client = get_qdrant_client()

    # Convert to Qdrant points
    qdrant_points = []
    for i, point in enumerate(points):
        if "vector" not in point:
            continue

        qdrant_points.append(
            qmodels.PointStruct(
                id=point.get("id", i),
                vector=point["vector"],
                payload={
                    k: v
                    for k, v in point.items()
                    if k not in ("id", "vector")
                },
            )
        )

    if qdrant_points:
        # Upsert in batches
        batch_size = 100
        for i in range(0, len(qdrant_points), batch_size):
            batch = qdrant_points[i : i + batch_size]
            client.upsert(
                collection_name=collection_name,
                points=batch,
            )
            activity.heartbeat()

    return {"upserted": len(qdrant_points)}
