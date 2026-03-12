# Decisions Log

## 2026-03-05 — Build Bible finalized
- Architecture: Claude-native Phase 1a, pure Python + Anthropic SDK
- Memory: Two-layer (working files + Qdrant)
- Embeddings: nomic-embed-text via Ollama (self-hosted)
- MCP: 4 slots (Qdrant, Filesystem, Tavily, Composio) + 1 reserved
- Budget: $13-38/month confirmed
- No framework (LangGraph deferred to Phase 2)

## 2026-02-28 — Tavily selected for web search (Session 3.3)
- Brave eliminated free tier Feb 12, 2026
- Tavily: 1,000 free credits/month, no CC required
- SearXNG as upgrade path when credits become constraint

## 2026-02-25 — Composio selected for platform MCP (Session 3.2)
- Replaces dedicated GitHub MCP server
- Absorbs Gmail + Google Drive into single connection
- Saved ~10-15 hours of build time
