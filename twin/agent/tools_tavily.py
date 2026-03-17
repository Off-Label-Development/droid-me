"""Tavily web search and content extraction tools.

Direct tool implementations (Option B) — same pattern as Qdrant tools.
Two tools exposed to Claude:
  - tavily_search: Web search with AI-optimized results
  - tavily_extract: Pull full content from specific URLs

Free tier: 1,000 credits/month (search=1 credit, extract=1 per 5 URLs).
Projected usage: ~235 credits/month at L2 steady state.
"""

from typing import Any, Optional

from tavily import TavilyClient

from twin.config.settings import TAVILY_API_KEY


# ── Client singleton ────────────────────────────────────────────

_client: Optional[TavilyClient] = None


def _get_client() -> TavilyClient:
    """Get or create the Tavily client singleton."""
    global _client
    if _client is None:
        if not TAVILY_API_KEY:
            raise ValueError(
                "TAVILY_API_KEY not set in .env. "
                "Get a free key at https://tavily.com"
            )
        _client = TavilyClient(api_key=TAVILY_API_KEY)
    return _client


# ── Tool: tavily_search ─────────────────────────────────────────

def tavily_search(
    query: str,
    search_depth: str = "basic",
    topic: str = "general",
    max_results: int = 5,
    include_answer: bool = True,
    time_range: Optional[str] = None,
    include_domains: Optional[list[str]] = None,
    exclude_domains: Optional[list[str]] = None,
) -> str:
    """Search the web via Tavily.

    Args:
        query: Search query string.
        search_depth: "basic" (1 credit) or "advanced" (2 credits).
        topic: "general", "news", or "finance".
        max_results: Number of results to return (default 5).
        include_answer: Include AI-synthesized answer (default True).
        time_range: Filter by recency: "day", "week", "month", "year".
        include_domains: Only search these domains.
        exclude_domains: Exclude these domains.

    Returns:
        Formatted search results for Claude to consume.
    """
    client = _get_client()

    kwargs: dict[str, Any] = {
        "query": query,
        "search_depth": search_depth,
        "topic": topic,
        "max_results": max_results,
        "include_answer": include_answer,
    }

    if time_range:
        kwargs["time_range"] = time_range
    if include_domains:
        kwargs["include_domains"] = include_domains
    if exclude_domains:
        kwargs["exclude_domains"] = exclude_domains

    try:
        response = client.search(**kwargs)
    except Exception as e:
        return f"Tavily search error: {e}"

    # Format results
    output_parts = []

    # Include synthesized answer if present
    if include_answer and response.get("answer"):
        output_parts.append(f"**Answer:** {response['answer']}\n")

    # Individual results
    results = response.get("results", [])
    if results:
        output_parts.append(f"**Sources ({len(results)}):**\n")
        for i, result in enumerate(results, 1):
            title = result.get("title", "No title")
            url = result.get("url", "")
            content = result.get("content", "")
            score = result.get("score", 0)
            output_parts.append(
                f"[{i}] {title}\n"
                f"  URL: {url}\n"
                f"  Relevance: {score:.3f}\n"
                f"  {content[:500]}"
            )
    else:
        output_parts.append("No results found.")

    return "\n\n".join(output_parts)


# ── Tool: tavily_extract ────────────────────────────────────────

def tavily_extract(
    urls: list[str],
) -> str:
    """Extract full content from specific URLs.

    Use this when you need the complete text of a webpage,
    not just a search snippet. Costs 1 credit per 5 URLs.

    Args:
        urls: List of URLs to extract content from (max 20).

    Returns:
        Extracted content from each URL.
    """
    client = _get_client()

    if len(urls) > 20:
        return "Error: Maximum 20 URLs per extract call."

    try:
        response = client.extract(urls=urls)
    except Exception as e:
        return f"Tavily extract error: {e}"

    output_parts = []

    for result in response.get("results", []):
        url = result.get("url", "")
        content = result.get("raw_content", "")
        # Truncate very long extractions to keep context manageable
        if len(content) > 3000:
            content = content[:3000] + "\n...[truncated]"
        output_parts.append(f"**{url}**\n{content}")

    failed = response.get("failed_results", [])
    if failed:
        output_parts.append(
            f"\n**Failed to extract ({len(failed)}):** "
            + ", ".join(str(f) for f in failed)
        )

    if not output_parts:
        return "No content extracted."

    return "\n\n---\n\n".join(output_parts)


# ── Anthropic tool definitions ──────────────────────────────────

TAVILY_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "tavily_search",
        "description": (
            "Search the web for current information. Use this for any "
            "question requiring up-to-date data, recent events, technology "
            "lookups, competitive research, or anything beyond the twin's "
            "existing knowledge. Returns AI-optimized summaries and source URLs."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query.",
                },
                "search_depth": {
                    "type": "string",
                    "enum": ["basic", "advanced"],
                    "description": (
                        "'basic' (1 credit, faster) or 'advanced' "
                        "(2 credits, more thorough). Default: basic."
                    ),
                },
                "topic": {
                    "type": "string",
                    "enum": ["general", "news", "finance"],
                    "description": "Search topic category. Default: general.",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Number of results (default 5).",
                },
                "time_range": {
                    "type": "string",
                    "enum": ["day", "week", "month", "year"],
                    "description": "Optional recency filter.",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "tavily_extract",
        "description": (
            "Extract the full text content from one or more web page URLs. "
            "Use this when you need the complete content of a specific page, "
            "not just a search snippet. Costs 1 credit per 5 URLs."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "urls": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of URLs to extract (max 20).",
                },
            },
            "required": ["urls"],
        },
    },
]