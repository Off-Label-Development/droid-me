# Decisions Log

## 2026-03-23 — Week 3 Telegram integration complete
- Telegram bot successfully created and connected
- Message handling operational via Telegram interface
- Remote access validated from phone
- Week 3 milestone achieved ahead of schedule
- Moving to Week 4 polish phase

## 2026-03-21 — Qdrant successfully seeded with build documents
- Manual seeding completed as workaround for initial indexing
- qdrant_search validated with cost-viability and API cost model queries
- Retrieved relevant content with good semantic matching (scores 0.51-0.58)
- Long-term memory layer now operational
- Next: Composio authentication (GitHub + Gmail)

## 2026-03-21 — All 6 MCP tools validated
- qdrant_search: Working (seed documents now indexed)
- qdrant_upsert: Working (stored test decision successfully)
- tavily_search: Working (retrieved Claude Opus 4.6 pricing)
- tavily_extract: Working (pulled full Anthropic pricing page)
- fs_read/fs_write/fs_list: Working (tested 2026-03-05 and 2026-03-21)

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
