# Session 3 — v2 → v3 Patch Notes

**Date:** February 28, 2026  
**Trigger:** Session 3.3 web search evaluation revealed Brave free tier elimination (Feb 12, 2026). Thorough landscape review of 6 candidates completed. Slot 3 resolved from ambiguous "Brave/Tavily" to definitive Tavily with documented upgrade path.  
**Companion document:** Session 3.3 — Web Search MCP Server Evaluation (full landscape analysis, decision matrix, all 6 candidates evaluated)

---

## Patch 1: Document Header

**Change:** Update version marker and date range.

```
BEFORE:
**v2 Changes:** Updated MCP strategy incorporating Composio (Tier 4 Platform MCP), 
revised server allocation, compressed timeline

AFTER:
**v2 Changes:** Updated MCP strategy incorporating Composio (Tier 4 Platform MCP), 
revised server allocation, compressed timeline  
**v3 Changes (Session 3.3):** Slot 3 resolved — Tavily MCP replaces Brave/Tavily 
ambiguity. Brave free tier eliminated Feb 12, 2026. Full web search landscape 
evaluation completed. SearXNG documented as upgrade path. Tavily tool capabilities 
detailed.
```

---

## Patch 2: §1 Server Allocation Table

**Change:** Resolve "Brave/Tavily" ambiguity to definitive Tavily.

```
BEFORE:
| **3** | **Web Search** (Brave/Tavily) | Tier 1 | Web research — primary research 
capability | Research (primary), all |

AFTER:
| **3** | **Tavily MCP** | Tier 1 (official) | Web research + content extraction — 
primary research capability | Research (primary), all |
```

---

## Patch 3: §1 Slot 3 Detail Section — Full Replacement

**Replace the entire "Slot 3: Web Search MCP" section with:**

### Slot 3: Tavily MCP — Web Research & Content Extraction

*Decision rationale: See Session 3.3 for full 6-candidate evaluation and decision matrix.*

Brave Search's free API tier was eliminated on February 12, 2026. New users now require a credit card and receive only $5/month in credits (~1,000 queries) before metered billing at $5/1K requests. This disqualified Brave as the default for a cost-conscious Phase 1a build. DuckDuckGo scored only 10% accuracy in MCPBench testing. SearXNG (self-hosted metasearch) is the strongest long-term option but adds deployment complexity incompatible with the April timeline.

**Tavily** (`tavily-mcp`, official) won on the combination of genuinely free tier (1,000 credits/month, no credit card), zero local deployment (remote MCP URL available), and AI-optimized output with built-in content extraction.

**Tools provided (4):**

| Tool | Purpose | Credit Cost |
|------|---------|-------------|
| `tavily-search` | Web search with structured results | 1 credit (basic), 2 (advanced) |
| `tavily-extract` | Pull full content from specific URLs (up to 20) | 1 credit per 5 URLs (basic) |
| `tavily-map` | Discover all links/structure of a website | 1 credit per 10 pages |
| `tavily-crawl` | Traverse + extract from a site (map + extract combined) | Sum of map + extract costs |

**Response flexibility — three output layers per search:**

The `tavily-search` tool returns up to three layers of content simultaneously, toggled by parameters:

| Field | Parameter | What It Returns | Default |
|-------|-----------|----------------|---------|
| `content` | *(always included)* | NLP-summarized snippet — AI-optimized, concise | Always on |
| `raw_content` | `include_raw_content: true` | Cleaned and parsed HTML of the full page. Pass `"markdown"` instead of `true` to get markdown-formatted output. | Off |
| `answer` | `include_answer: "basic"` or `"advanced"` | LLM-generated synthesized answer to the query itself, grounded on search results | Off |

This means a single search call can return quick AI summaries for efficient token use, full page content when deeper analysis is needed, or a pre-synthesized answer — or all three. The typical pattern for the twin: search with `include_raw_content=false` for quick lookups (1 credit), then use `tavily-extract` on specific URLs when full content is needed for deeper analysis. This keeps credit usage efficient while preserving the full-content pathway.

Additional search parameters include `search_depth` (basic/advanced), `topic` (general/news/finance), `time_range` (day/week/month/year), `include_domains`/`exclude_domains` for scoping, `chunks_per_source` for controlling content density, and `include_images` for visual results.

**Configuration (two options):**

Option A — Remote MCP URL (zero local deployment, recommended for Phase 1a):
```
https://mcp.tavily.com/mcp/?tavilyApiKey=<your-api-key>
```

Option B — Local npm server:
```json
{
  "mcpServers": {
    "tavily": {
      "command": "npx",
      "args": ["-y", "tavily-mcp@latest"],
      "env": {
        "TAVILY_API_KEY": "${TAVILY_API_KEY}"
      }
    }
  }
}
```

**Upgrade path: Tavily → SearXNG (self-hosted)**

When Tavily's 1,000 free credits/month becomes a constraint, or if privacy requirements escalate (queries currently route through Tavily's cloud), SearXNG is the migration target. SearXNG is a self-hosted Docker-native metasearch engine aggregating 70+ search engines (Google, Bing, DuckDuckGo, Wikipedia, etc.) at zero cost forever. Multiple MCP servers exist (`mcp-searxng` by ihor-sokoliuk is the most featured). Setup is ~30 minutes; the MCP tool interface pattern is identical, so the twin's search invocations don't change — only the server behind them.

**Fallback:** Brave at $5/month remains a perfectly reasonable paid backup. Its official MCP server is the most battle-tested in the ecosystem.

---

## Patch 4: §4 Composio Risk Table — Correct Self-Hosted Reference

**Change:** The risk mitigation row references "P0 servers (Qdrant, Filesystem, Web Search) are self-hosted, unaffected." With Tavily as a cloud API, this needs correction.

```
BEFORE:
| Service outage | P0 servers (Qdrant, Filesystem, Web Search) are self-hosted, 
unaffected. |

AFTER:
| Service outage | P0 servers Qdrant and Filesystem are self-hosted, unaffected. 
Tavily (Slot 3) is cloud-hosted but independent of Composio — separate failure 
domain. SearXNG self-hosted upgrade available if cloud dependency becomes a concern. |
```

---

## Patch 5: §8 Monthly Budget — Add Clarification

**Change:** Cost estimate remains $45-120/month. Add note clarifying web search is now confirmed $0.

```
BEFORE (if present):
Estimated $45-120/month

AFTER:
Estimated $45-120/month, dominated by Claude API usage. Web search (Slot 3) confirmed 
$0 via Tavily free tier (1,000 credits/month, no credit card required). Overage is 
opt-in PAYG at $0.008/credit only if explicitly enabled. SearXNG upgrade path would 
reduce search cost to $0 permanently regardless of volume.
```

---

## Patch 6: §11 Decisions Summary — Add Slot 3 Resolution

**Add row:**

```
| Web Search (Slot 3) | Tavily MCP (free tier) | Brave eliminated free tier Feb 2026. 
Tavily: genuinely free (1K credits/mo, no CC), zero deployment (remote MCP URL), 
AI-optimized output + raw content + extract/crawl tools. SearXNG as upgrade path. 
See Session 3.3 for full evaluation. |
```

---

## Patch 7: §12 References — Add Tavily & Web Search Entries

**Add to the references table:**

### Tavily (Web Search — Slot 3)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R28 | Tavily MCP Server (Official) | https://github.com/tavily-ai/tavily-mcp | Official MCP server, remote URL + local install |
| R29 | Tavily API Reference (Search) | https://docs.tavily.com/documentation/api-reference/endpoint/search | Full parameter documentation including `include_raw_content`, `include_answer` |
| R30 | Tavily Credits & Pricing | https://docs.tavily.com/documentation/api-credits | Free tier: 1,000 credits/mo, no CC |
| R31 | Tavily Python SDK | https://github.com/tavily-ai/tavily-python | Search, Extract, Crawl, Map, Research APIs |
| R32 | Tavily MCP Docs | https://docs.tavily.com/documentation/mcp | Remote MCP URL setup, Claude Desktop & Cursor config |
| R33 | Tavily LangChain Integration | https://github.com/tavily-ai/langchain-tavily | `include_raw_content` markdown option documented here |

### Web Search Landscape (Session 3.3)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R34 | Brave Free Tier Removal (Feb 2026) | https://www.implicator.ai/brave-drops-free-search-api-tier-puts-all-developers-on-metered-billing/ | Developer impact analysis |
| R35 | SearXNG MCP (ihor-sokoliuk) | https://github.com/ihor-sokoliuk/mcp-searxng | Best-featured SearXNG MCP server (upgrade path) |
| R36 | SearXNG + Crawl4AI MCP | https://github.com/luxiaolei/searxng-crawl4ai-mcp | Combined search + scraping stack |
| R37 | MCPBench Evaluation | https://arxiv.org/html/2504.11094v1 | DDG 10% accuracy, Brave/Bing 64%, response time benchmarks |
| R38 | MCP Server Benchmark (AIMultiple) | https://aimultiple.com/browser-mcp | Tavily 45% success, Firecrawl fastest at 7s |
| R39 | Tavily vs Alternatives Comparison | https://skywork.ai/skypage/en/tavily-search-ai-toolkit/ | Feature comparison across search MCP ecosystem |

---

## Summary of All Changes

| Section | What Changed | Why |
|---------|-------------|-----|
| Header | Added v3 change log | Traceability |
| §1 Server Allocation table | "Brave/Tavily" → "Tavily MCP" | Slot 3 resolved |
| §1 Slot 3 detail | Full rewrite with Tavily tools, output layers, config, upgrade path | Was 3 sentences; now comprehensive |
| §4 Composio risk table | Corrected self-hosted reference | Tavily is cloud, not self-hosted |
| §8 Budget | Confirmed $0 web search cost | Brave free tier assumption was stale |
| §11 Decisions | Added Slot 3 row | Decision wasn't recorded |
| §12 References | Added R28-R39 (12 new references) | Tavily + landscape documentation |

**No changes to:** Slots 1, 2, 4, 5; orchestration (§3-§7); capability gap analysis (§9); implementation timeline (§10); governance framework (§8).