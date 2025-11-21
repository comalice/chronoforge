"""Embedding service using TEI (Text Embeddings Inference)."""

import httpx

from app.config import settings


async def get_embeddings(
    texts: list[str],
    instruction: str = "passage",
) -> list[list[float]]:
    """
    Get embeddings for a list of texts using TEI.

    Args:
        texts: List of texts to embed
        instruction: Either "query" or "passage" for NV-Embed-v2 instruction prefix

    Returns:
        List of embedding vectors
    """
    # TEI uses OpenAI-compatible API
    async with httpx.AsyncClient(timeout=60.0) as client:
        # For NV-Embed-v2, we prepend instruction prefix
        # "query: " for search queries, "passage: " for documents
        prefixed_texts = [f"{instruction}: {text}" for text in texts]

        response = await client.post(
            f"{settings.tei_url}/embed",
            json={
                "inputs": prefixed_texts,
                "normalize": True,
                "truncate": True,
            },
        )

        response.raise_for_status()
        return response.json()


async def get_query_embedding(query: str) -> list[float]:
    """Get embedding for a search query."""
    embeddings = await get_embeddings([query], instruction="query")
    return embeddings[0]


async def get_document_embeddings(documents: list[str]) -> list[list[float]]:
    """Get embeddings for documents/passages."""
    return await get_embeddings(documents, instruction="passage")
