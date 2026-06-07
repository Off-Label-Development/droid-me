"""Qdrant deep memory tools.

Direct tool implementations (Option B) — called in-process by the
agent loop, not via MCP. Wraps Qdrant search and store operations
with Ollama embeddings (nomic-embed-text, 768 dims).

Refactor to MCP server (Option C): wrap these same functions in
FastMCP decorators. Business logic stays identical.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import requests
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    Range,
    VectorParams,
)

from twin.config.settings import (
    OLLAMA_HOST,
    OLLAMA_PORT,
    OLLAMA_EMBED_MODEL,
    QDRANT_COLLECTION,
    QDRANT_HOST,
    QDRANT_PORT,
    QDRANT_VECTOR_SIZE,
    QDRANT_DEDUP_THRESHOLD,
)


# ── Embedding via Ollama ────────────────────────────────────────

def _embed(text: str) -> list[float]:
    """Generate embedding vector via Ollama.

    Args:
        text: The text to embed.

    Returns:
        768-dimensional float vector.

    Raises:
        ConnectionError: If Ollama is unreachable.
        ValueError: If embedding response is malformed.
    """
    try:
        response = requests.post(
            f"http://{OLLAMA_HOST}:{OLLAMA_PORT}/api/embeddings",
            json={"model": OLLAMA_EMBED_MODEL, "prompt": text},
            timeout=30,
        )
        response.raise_for_status()
    except requests.ConnectionError:
        raise ConnectionError(
            f"Cannot reach Ollama at {OLLAMA_HOST}:{OLLAMA_PORT}. "
            "Is the Docker container running?"
        )

    data = response.json()
    if "embedding" not in data:
        raise ValueError(f"Unexpected Ollama response: {data}")

    return data["embedding"]


# ── Qdrant client singleton ─────────────────────────────────────

_client: Optional[QdrantClient] = None


def _get_client() -> QdrantClient:
    """Get or create the Qdrant client singleton."""
    global _client
    if _client is None:
        _client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    return _client


def _ensure_collection() -> None:
    """Create the collection if it doesn't exist."""
    client = _get_client()
    collections = [c.name for c in client.get_collections().collections]
    if QDRANT_COLLECTION not in collections:
        client.create_collection(
            collection_name=QDRANT_COLLECTION,
            vectors_config=VectorParams(
                size=QDRANT_VECTOR_SIZE,
                distance=Distance.COSINE,
            ),
        )


# ── Tool: qdrant_search ─────────────────────────────────────────

def qdrant_search(
    query: str,
    domain: Optional[str] = None,
    source: Optional[str] = None,
    min_confidence: float = 0.3,
    limit: int = 5,
    score_threshold: Optional[float] = None,
) -> str:
    """Search deep memory by semantic similarity.

    Args:
        query: Natural language search query.
        domain: Filter by domain (e.g., "supply_chain", "healthcare").
        source: Filter by source (e.g., "conversation", "research").
        min_confidence: Minimum confidence threshold (0-1).
        limit: Maximum number of results.
        score_threshold: Minimum semantic similarity score (for cosine similarity,
            typically -1.0–1.0). Results below this value are dropped. None means
            no floor (current behavior). Use 0.7+ for high-confidence retrieval contexts.

    Returns:
        Formatted string of search results for Claude to consume.
    """
    _ensure_collection()
    client = _get_client()

    # Check if collection has any points
    collection_info = client.get_collection(QDRANT_COLLECTION)
    if collection_info.points_count == 0:
        return "Deep memory is empty. No documents have been indexed yet."

    # Build filters
    must_conditions = []
    if domain:
        must_conditions.append(
            FieldCondition(key="domain", match=MatchValue(value=domain))
        )
    if source:
        must_conditions.append(
            FieldCondition(key="source", match=MatchValue(value=source))
        )
    if min_confidence > 0:
        must_conditions.append(
            FieldCondition(key="confidence", range=Range(gte=min_confidence))
        )

    query_filter = Filter(must=must_conditions) if must_conditions else None

    # Embed and search
    query_vector = _embed(query)
    query_kwargs: dict[str, Any] = {
        "collection_name": QDRANT_COLLECTION,
        "query": query_vector,
        "query_filter": query_filter,
        "limit": limit,
    }
    if score_threshold is not None:
        query_kwargs["score_threshold"] = score_threshold
    results = client.query_points(**query_kwargs).points

    if not results:
        return f"No results found for: {query}"

    # Format results for Claude
    output_parts = []
    for i, result in enumerate(results, 1):
        payload = result.payload
        output_parts.append(
            f"[{i}] (score: {result.score:.3f})\n"
            f"  Content: {payload.get('content', 'N/A')}\n"
            f"  Source: {payload.get('source', 'N/A')} | "
            f"Domain: {payload.get('domain', 'N/A')} | "
            f"Confidence: {payload.get('confidence', 'N/A')}\n"
            f"  Tags: {payload.get('tags', [])}"
        )

    return f"Found {len(results)} results for: {query}\n\n" + "\n\n".join(output_parts)


# ── Tool: qdrant_upsert ──────────────────────────────────────────

def qdrant_upsert(
    content: str,
    source: str = "conversation",
    domain: str = "general",
    tags: Optional[list[str]] = None,
    confidence: float = 1.0,
    owner_endorsed: bool = False,
    similarity_dedup_thresh: float = QDRANT_DEDUP_THRESHOLD,
) -> str:
    """Store information in deep memory.

    Includes near-duplicate detection (cosine > 0.92) — if a
    semantically similar chunk exists, it updates rather than
    duplicates.

    Args:
        content: The text to store.
        source: Origin type ("obsidian", "conversation", "research",
                "code", "decision").
        domain: Knowledge domain ("supply_chain", "healthcare",
                "investment", "general").
        tags: Flexible tags for categorization.
        confidence: How current/reliable (0-1). Default 1.0.
        owner_endorsed: Explicitly validated by the user?
        similarity_dedup_thresh: Cosine similarity threshold value
            above which entries are duplicative and updated

    Returns:
        Confirmation message with point ID and action taken.
    """
    _ensure_collection()
    client = _get_client()

    vector = _embed(content)
    now = datetime.now(timezone.utc).isoformat()

    # Near-duplicate check
    collection_info = client.get_collection(QDRANT_COLLECTION)
    if collection_info.points_count > 0:
        similar = client.query_points(
            collection_name=QDRANT_COLLECTION,
            query=vector,
            limit=1,
            score_threshold=similarity_dedup_thresh,
        ).points

        if similar:
            existing = similar[0]
            client.set_payload(
                collection_name=QDRANT_COLLECTION,
                points=[existing.id],
                payload={
                    "content": content,
                    "source": source,
                    "domain": domain,
                    "tags": tags or [],
                    "confidence": confidence,
                    "owner_endorsed": owner_endorsed,
                    "updated_at": now,
                },
            )
            return (
                f"Updated existing memory (ID: {existing.id}, "
                f"similarity: {existing.score:.3f}). "
                f"Content refreshed rather than duplicated."
            )

    # New point
    point_id = str(uuid.uuid4())
    client.upsert(
        collection_name=QDRANT_COLLECTION,
        points=[
            PointStruct(
                id=point_id,
                vector=vector,
                payload={
                    "content": content,
                    "source": source,
                    "domain": domain,
                    "tags": tags or [],
                    "confidence": confidence,
                    "owner_endorsed": owner_endorsed,
                    "created_at": now,
                    "updated_at": now,
                },
            )
        ],
    )
    return f"Stored new memory (ID: {point_id}). Source: {source}, Domain: {domain}."


# ── Anthropic tool definitions ──────────────────────────────────
# These are passed to Claude so it knows what tools are available.

QDRANT_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "qdrant_search",
        "description": (
            "Search the user's deep memory (Qdrant vector database) by semantic "
            "similarity. Use this to find past decisions, research, conversations, "
            "code patterns, or domain knowledge. Returns the most relevant chunks "
            "with source, domain, confidence, and similarity score metadata. "
            "Use score_threshold (e.g. 0.75) for high-confidence retrieval contexts "
            "such as identity, decisions, or active project state; omit or lower it "
            "for broad exploratory searches."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Natural language search query.",
                },
                "domain": {
                    "type": "string",
                    "description": (
                        "Optional domain filter: 'supply_chain', 'healthcare', "
                        "'investment', 'general'."
                    ),
                },
                "source": {
                    "type": "string",
                    "description": (
                        "Optional source filter: 'obsidian', 'conversation', "
                        "'research', 'code', 'decision'."
                    ),
                },
                "limit": {
                    "type": "integer",
                    "description": "Max results to return (default 5).",
                },
                "score_threshold": {
                    "type": "number",
                    "description": (
                        "Optional minimum semantic similarity score (for cosine, typically -1.0–1.0). "
                        "Results below this value are dropped. Omit for no filter "
                        "(current behavior). Recommended: 0.7+ for high-confidence "
                        "contexts; leave unset for broad recall."
                    ),
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "qdrant_upsert",
        "description": (
            "Store information in the user's deep memory (Qdrant). Use this to "
            "persist important decisions, research findings, or knowledge "
            "that should be retrievable in future sessions. Automatically "
            "detects and updates near-duplicates."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "The text content to store.",
                },
                "source": {
                    "type": "string",
                    "description": (
                        "Origin: 'obsidian', 'conversation', 'research', "
                        "'code', 'decision'. Default: 'conversation'."
                    ),
                },
                "domain": {
                    "type": "string",
                    "description": (
                        "Knowledge domain: 'supply_chain', 'healthcare', "
                        "'investment', 'general'. Default: 'general'."
                    ),
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional tags for categorization.",
                },
            },
            "required": ["content"],
        },
    },
]