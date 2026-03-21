#!/usr/bin/env python3
"""
chunk_and_upsert.py

Chunks a markdown document by ## headings, applies 10% overlap between
consecutive chunks, generates embeddings via Ollama, and upserts to Qdrant.

Usage:
    python chunk_and_upsert.py <filepath> [--source research] [--domain general]
    python chunk_and_upsert.py docs/build-bible.md --source research --domain general

Purge all chunks for a source/domain before re-indexing:
    python chunk_and_upsert.py --purge --source research --domain general
"""

import argparse
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchValue, PointStruct, VectorParams

# ── Config ────────────────────────────────────────────────────────────────────

QDRANT_URL       = "http://localhost:6333"
OLLAMA_URL       = "http://localhost:11434"
EMBED_MODEL      = "nomic-embed-text"
COLLECTION_NAME  = "twin_knowledge"
VECTOR_SIZE      = 768          # nomic-embed-text dimensions

MAX_CHUNK_CHARS  = 1500         # target chunk size
OVERLAP_CHARS    = 150          # 10% overlap
SLEEP_BETWEEN    = 0.5          # seconds between upserts (rate limit safety)

# ── Qdrant client ─────────────────────────────────────────────────────────────

client = QdrantClient(url=QDRANT_URL)


def ensure_collection():
    """Create collection if it doesn't exist."""
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION_NAME not in existing:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )
        print(f"[init] Created collection '{COLLECTION_NAME}'")
    else:
        print(f"[init] Collection '{COLLECTION_NAME}' exists")


# ── Embedding ─────────────────────────────────────────────────────────────────

def embed(text: str) -> list[float]:
    """Generate embedding via Ollama."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["embedding"]


# ── Chunking ──────────────────────────────────────────────────────────────────

def split_by_headings(text: str) -> list[tuple[str, str]]:
    """
    Split markdown by ## headings.
    Returns list of (heading, body) tuples.
    Preserves the heading text as part of the chunk for context.
    """
    # Match ## headings (not ### or deeper — those stay inside their section)
    pattern = re.compile(r'^(## .+)$', re.MULTILINE)
    positions = [(m.start(), m.group(1)) for m in pattern.finditer(text)]

    sections = []
    for i, (start, heading) in enumerate(positions):
        end = positions[i + 1][0] if i + 1 < len(positions) else len(text)
        body = text[start:end].strip()
        sections.append((heading, body))

    # Handle any content before the first ## heading
    if positions:
        preamble = text[:positions[0][0]].strip()
        if preamble:
            sections.insert(0, ("(preamble)", preamble))
    else:
        # No ## headings found — treat entire doc as one section
        sections.append(("(document)", text.strip()))

    return sections


def chunk_section(heading: str, body: str, max_chars: int, overlap: int) -> list[str]:
    """
    Chunk a section into max_chars pieces with overlap.
    Each chunk is prefixed with the heading for context.
    """
    if len(body) <= max_chars:
        return [body]

    chunks = []
    start = 0
    while start < len(body):
        end = start + max_chars
        chunk = body[start:end]

        # Don't cut mid-word — walk back to last space
        if end < len(body) and not body[end].isspace():
            last_space = chunk.rfind(' ')
            if last_space > max_chars // 2:  # only backtrack if we found a reasonable split
                chunk = chunk[:last_space]
                end = start + last_space

        chunks.append(chunk.strip())
        # Next chunk starts overlap chars before the end of this one
        start = end - overlap

    return chunks


def chunk_document(text: str, max_chars: int = MAX_CHUNK_CHARS,
                   overlap: int = OVERLAP_CHARS) -> list[dict]:
    """
    Full pipeline: split by headings → chunk each section → return list of
    dicts with 'content', 'heading', 'chunk_index', 'total_chunks'.
    """
    sections = split_by_headings(text)
    all_chunks = []

    for heading, body in sections:
        raw_chunks = chunk_section(heading, body, max_chars, overlap)
        for i, chunk in enumerate(raw_chunks):
            all_chunks.append({
                "content": chunk,
                "heading": heading,
                "chunk_index": i,
                "total_chunks": len(raw_chunks),
            })

    return all_chunks


# ── Upsert ────────────────────────────────────────────────────────────────────

def upsert_chunk(chunk: dict, source: str, domain: str,
                 filepath: str, tags: list[str] | None = None) -> str:
    """Embed and upsert a single chunk. Returns the point ID."""
    now = datetime.now(timezone.utc).isoformat()
    point_id = str(uuid.uuid4())

    vector = embed(chunk["content"])

    payload = {
        "content":       chunk["content"],
        "source":        source,
        "domain":        domain,
        "heading":       chunk["heading"],
        "chunk_index":   chunk["chunk_index"],
        "total_chunks":  chunk["total_chunks"],
        "filepath":      filepath,
        "created_at":    now,
        "updated_at":    now,
        "tags":          tags or [],
        "confidence":    1.0,
        "owner_endorsed": False,
    }

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=[PointStruct(id=point_id, vector=vector, payload=payload)],
    )
    return point_id


# ── Purge ─────────────────────────────────────────────────────────────────────

def purge(source: str, domain: str) -> int:
    """Delete all points matching source + domain. Returns count deleted."""
    result = client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=Filter(
            must=[
                FieldCondition(key="source", match=MatchValue(value=source)),
                FieldCondition(key="domain", match=MatchValue(value=domain)),
            ]
        ),
    )
    # Scroll to verify
    remaining, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=Filter(
            must=[
                FieldCondition(key="source", match=MatchValue(value=source)),
                FieldCondition(key="domain", match=MatchValue(value=domain)),
            ]
        ),
        limit=1,
    )
    print(f"[purge] Deleted points with source='{source}', domain='{domain}'")
    print(f"[purge] Remaining points with that filter: {len(remaining)}")
    return len(remaining)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Chunk and upsert markdown docs to Qdrant")
    parser.add_argument("filepath", nargs="?", help="Path to markdown file")
    parser.add_argument("--source",  default="research", help="Payload source field (default: research)")
    parser.add_argument("--domain",  default="general",  help="Payload domain field (default: general)")
    parser.add_argument("--tags",    nargs="*",          help="Optional tags list")
    parser.add_argument("--purge",   action="store_true",help="Purge existing chunks for source+domain before upserting")
    parser.add_argument("--purge-only", action="store_true", help="Purge only, don't upsert")
    args = parser.parse_args()

    ensure_collection()

    # Purge if requested
    if args.purge or args.purge_only:
        purge(args.source, args.domain)
        if args.purge_only:
            sys.exit(0)

    if not args.filepath:
        print("Error: filepath required unless using --purge-only")
        parser.print_help()
        sys.exit(1)

    filepath = Path(args.filepath)
    if not filepath.exists():
        print(f"Error: file not found: {filepath}")
        sys.exit(1)

    text = filepath.read_text(encoding="utf-8")
    chunks = chunk_document(text)

    print(f"\n[chunk] {filepath.name} → {len(chunks)} chunks")
    print(f"        max_chars={MAX_CHUNK_CHARS}, overlap={OVERLAP_CHARS}")
    print(f"        source='{args.source}', domain='{args.domain}'")
    print()

    success = 0
    failed  = 0

    for i, chunk in enumerate(chunks):
        preview = chunk["content"][:60].replace("\n", " ")
        try:
            point_id = upsert_chunk(
                chunk=chunk,
                source=args.source,
                domain=args.domain,
                filepath=str(filepath),
                tags=args.tags or [],
            )
            print(f"  [{i+1:03d}/{len(chunks)}] ✓  {chunk['heading'][:40]:<40} | {preview}...")
            success += 1
        except Exception as e:
            print(f"  [{i+1:03d}/{len(chunks)}] ✗  {chunk['heading'][:40]:<40} | ERROR: {e}")
            failed += 1

        time.sleep(SLEEP_BETWEEN)

    print(f"\n[done] {success} succeeded, {failed} failed")

    # Final collection stats
    info = client.get_collection(COLLECTION_NAME)
    print(f"[qdrant] Total points in '{COLLECTION_NAME}': {info.points_count}")


if __name__ == "__main__":
    main()