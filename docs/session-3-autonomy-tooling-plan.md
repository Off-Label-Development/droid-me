# Session 3 — Autonomy & Tooling Implementation Plan (v2)

**Date:** February 25–28, 2026  
**Scope:** Maximizing L1-L2 autonomy within Claude-native Phase 1a  
**Goal:** Concrete implementation plan for MCP servers, orchestration, task decomposition, output routing, guardrails, and remote access for April-May travel  
**v2 Changes:** Updated MCP strategy incorporating Composio (Tier 4 Platform MCP), revised server allocation, compressed timeline

---

## 1. MCP Server Strategy

### The Integration Layer

MCP is the twin's nervous system — every external tool connection runs through it. The ecosystem has matured to ~16,000+ community servers, with official implementations from GitHub, Qdrant, and the reference filesystem server. But the ecosystem now includes four distinct tiers with very different effort profiles.

### MCP Ecosystem Tiers

| Tier | What It Is | Examples | Build Effort | Maintenance |
|------|-----------|----------|-------------|-------------|
| **Tier 1: Official/Reference** | Maintained by the service provider or MCP project | GitHub MCP, Qdrant MCP, Filesystem MCP | Medium per server | Provider maintains |
| **Tier 2: Community** | Single-purpose, independent developers | Notion MCP, various DB connectors | Medium per server | You maintain (abandonment risk) |
| **Tier 3: Aggregator/Gateway** | Meta-servers routing to multiple backends | MetaMCP, combine-mcp, mcgravity | Medium once | Aggregator + all backends |
| **Tier 4: Platform MCP** | Managed integration platforms with auth handling | Composio, Pipedream, Klavis | Low once | They maintain |

**Key insight (Session 3.2):** Tier 4 platforms like Composio can absorb what would otherwise be 3+ individual server deployments into a single managed MCP connection — with professionally maintained OAuth, API adapters, and error handling. This compresses the build timeline significantly.

### Server Allocation (Revised)

| Slot | Server | Tier | Purpose | Twin Domain |
|------|--------|------|---------|-------------|
| **1** | **Qdrant MCP** | Tier 1 (official) | Deep memory retrieval — semantic search across knowledge base | All domains |
| **2** | **Filesystem MCP** | Tier 1 (reference) | Read/write files, manage outputs, access working memory | Development, Writing |
| **3** | **Web Search** (Brave/Tavily) | Tier 1 | Web research — primary research capability | Research (primary), all |
| **4** | **Composio Rube MCP** | Tier 4 (platform) | GitHub, Gmail, Google Drive — managed auth, 500+ apps available | Development, Writing, Comms |
| **5** | *Open* | Reserved | Earned by friction log (candidates: Twin Orchestrator custom server) | — |

**What changed from v1:** Composio replaces the dedicated GitHub MCP server (P1) and absorbs the Google Drive (P2) and Email (deferred) slots into a single connection. Net server count drops from a projected 6+ to 4, while capabilities expand.

### Slot 1: Qdrant MCP Server — Deep Memory Bridge

The official Qdrant MCP server (`qdrant/mcp-server-qdrant`) provides two tools: `qdrant-store` (save information) and `qdrant-find` (semantic search). It auto-creates collections and supports FastEmbed models for local embedding.

**Configuration:**
```json
{
  "qdrant": {
    "command": "uvx",
    "args": [
      "mcp-server-qdrant",
      "--qdrant-url", "http://localhost:6333",
      "--qdrant-api-key", "${QDRANT_API_KEY}",
      "--collection-name", "twin_knowledge"
    ]
  }
}
```

**Embedding decision:** The official server defaults to `sentence-transformers/all-MiniLM-L6-v2` via FastEmbed. For Phase 1a, this is acceptable — it runs locally. When we deploy the full Ollama embedding pipeline (nomic-embed-text / BGE-M3), we'll either configure the MCP server to use the Ollama endpoint or manage embeddings in the Python agent layer directly. Both paths are clean.

### Slot 2: Filesystem MCP Server

The reference implementation (`@modelcontextprotocol/server-filesystem`) provides sandboxed file operations: read, write, list, move, search, edit.

**Security configuration:** Restrict to specific directories:
- `/twin/outputs/` — deliverables
- `/twin/memories/` — working memory (Claude Memory Tool storage)
- `/twin/scratch/` — temporary workspace
- Project-specific directories as needed

### Slot 3: Web Search MCP

Brave Search (reference implementation) or Tavily for structured research results. Kept as dedicated self-hosted server rather than routed through Composio's premium search tools — ensures reliability and avoids premium tool call limits.

### Slot 4: Composio Rube MCP — The Platform Layer

Composio's Rube MCP server connects to 500+ apps through a single intelligent endpoint. It dynamically loads only relevant tools per task (from a pool of 10,000+), solving the context tax problem that would occur if all tools were exposed simultaneously.

**Why Composio over Pipedream:** Single-endpoint architecture (vs. per-app servers), Python SDK with native Anthropic provider, MIT licensed and self-hostable, dynamic tool curation built-in, more generous free tier (1,000 calls/hour vs. 10K/month).

**Phase 1a authenticated toolkits:**
- **GitHub** (792 tools) — repo management, PRs, issues, actions, code security. Replaces dedicated GitHub MCP server with managed OAuth.
- **Gmail** — email drafting and management. Available immediately, no additional build.
- **Google Drive** — document sharing and collaborative outputs. Authenticated when first needed.

**Integration pattern:**
```python
from composio import Composio
composio = Composio()
tools = composio.tools.get(user_id="the user", toolkits=["GITHUB", "GMAIL"])
```

**Composio-specific risks and mitigations:**

| Risk | Mitigation |
|------|------------|
| Service outage | P0 servers (Qdrant, Filesystem, Web Search) are self-hosted, unaffected. Only GitHub/Google integrations go offline. |
| Free tier limits | 1,000 calls/hour is ~16/min. $29/mo paid tier within budget if needed. |
| Credentials through Composio | SOC 2 Type II. Use scoped tokens with minimum permissions. |
| Company risk | MIT licensed, self-hostable. MCP interface is standard — migration to direct servers is straightforward. |

### Tier 3 Aggregators — Deferred

MetaMCP is the leading aggregator (Docker, GUI management, namespace routing, middleware). Evaluated and deferred for Phase 1a — the overhead of running it (Postgres + app) exceeds the value at 4 servers. Revisit at Phase 2 if tool count exceeds 8 and Claude's tool selection degrades.

---

## 2. Claude Code SDK — Complement, Not Replacement

| Dimension | API-Based Twin (Primary) | Claude Code / Agent SDK |
|-----------|--------------------------|------------------------|
| **Interface** | Programmatic (Python script, messaging bot) | Terminal (CLI) |
| **Strength** | Conversational, multi-turn, memory-rich | Codebase-aware, file-system-native, subagent delegation |
| **Best for** | Research, writing, analysis, decision support | Code generation, review, refactoring, project scaffolding |
| **Memory** | Memory Tool + Qdrant (two-layer) | CLAUDE.md + agent memory directories |

**Recommendation:** Use Claude Code directly for the Development domain rather than rebuilding code-gen capabilities in the API twin. Share the Qdrant instance between both — decisions from research (API twin) are retrievable during development (Claude Code), and vice versa.

---

## 3. Orchestration Without a Daemon

### Three-Layer Orchestration

```
Layer 1: TRIGGERS (External)
├── Cron jobs (scheduled tasks)
├── File watchers (new files in designated directories)
├── Webhook receivers (GitHub events, email notifications)
└── Messaging bot (Telegram — see §7)
         │
         ▼
Layer 2: DISPATCHER (Python)
├── Parse trigger context
├── Load relevant working memory
├── Query Qdrant for relevant deep memory
├── Route to appropriate model (Sonnet vs Opus)
└── Invoke Claude API with full context
         │
         ▼
Layer 3: EXECUTION (Claude + MCP)
├── Claude reasons and plans
├── Calls MCP tools as needed (Qdrant, Filesystem, Web Search, Composio)
├── Updates working memory
├── Stores results in Qdrant
└── Routes output to destination
```

### Trigger Patterns for Phase 1a

| Trigger | Mechanism | Use Case | Frequency |
|---------|-----------|----------|-----------|
| **Morning briefing** | Cron (6 AM) | Summarize pending tasks, surface context, draft priorities | Daily |
| **Research digest** | Cron (weekly) | Scan sources, summarize relevant developments | Weekly |
| **New file processing** | `watchdog` (Python) | Document in `/twin/inbox/` → process and index | Event-driven |
| **GitHub event** | Webhook → Python receiver | PR opened, issue assigned, CI failure → analyze and draft | Event-driven |
| **Direct invocation** | CLI or messaging bot | "Hey twin, draft a proposal for X" | On-demand |

### n8n: Replaced

Python + `cron` + `watchdog` + Flask/FastAPI webhook receiver covers all Phase 1a trigger needs. MCP handles integrations; Python handles triggers. If complexity grows in Phase 2, revisit with a lightweight task queue (Redis + `rq`).

### Autonomy Assessment

| Level | Description | Phase 1a? |
|-------|-------------|-----------|
| L0 | Responds to direct prompts | ✅ Baseline |
| L1 | Completes defined tasks | ✅ Full support |
| L2 | Decomposes ambiguous requests | ✅ With memory context |
| L2.5 | Scheduled proactive work | ✅ Via cron triggers |
| L3 | Identifies work unprompted | ❌ Requires daemon (Phase 1b/2) |

---

## 4. Task Decomposition Patterns

### The Decomposition Protocol

**Step 1 — Context Loading:** Check working memory + query Qdrant for semantically relevant past work + load evaluation frameworks.

**Step 2 — Task Classification:**
- **Direct** (L1): Clear input/output. Execute immediately.
- **Decomposable** (L2): Ambiguous or multi-step. Decompose before executing.
- **Strategic** (L3+): Requires judgment about whether to act. Flag for the user.

**Step 3 — Decomposition (L2):** Generate task tree with clear inputs, outputs, and success criteria per subtask. Flag any BLOCKED subtasks requiring the user's judgment.

**Step 4 — Execution:** Sequential (or parallelized via Claude Code subagents). Results accumulate in working memory. Outputs routed to destination and indexed in Qdrant.

### Key Prompting Patterns

**Domain Routing:** "Before responding, check working memory for active projects and preferences in this domain. If ambiguous, classify and state your classification."

**Decomposition:** "For complex requests, produce a task decomposition plan. Show the plan before executing. Flag subtasks requiring approval as BLOCKED."

**Quality Gate:** "Before delivering output, evaluate against communication preferences (direct, concise, milestone-oriented) and value alignment (would the user endorse this?). Revise if needed."

---

## 5. Output Integration — Where Work Products Land

| Domain | Output Type | Destination | MCP Server |
|--------|-------------|-------------|------------|
| **Research** | Literature reviews, competitive analysis | `/twin/outputs/research/` | Filesystem |
| **Research** | Technology scouting | Qdrant + file output | Qdrant + Filesystem |
| **Development** | Code drafts, architecture proposals | GitHub branch/PR | Composio (GitHub) |
| **Development** | Code reviews | GitHub PR comments | Composio (GitHub) |
| **Writing** | Proposals, documentation | `/twin/outputs/writing/` | Filesystem |
| **Writing** | Email/message drafts | Messaging channel or clipboard | Composio (Gmail) or Telegram |
| **Analysis** | Data exploration | `/twin/outputs/analysis/` | Filesystem |
| **Operations** | Task lists, project updates | Working memory + messaging | Memory Tool + Telegram |
| **Meta** | Session summaries, decision logs | Working memory + Qdrant | Memory Tool + Qdrant |

### Output Quality Standards

Every twin output must be: format-appropriate, self-contained, the user-voiced (direct, concise, bold yet tender), traceable (sources cited, reasoning visible), and indexed (meaningful outputs stored in Qdrant).

---

## 6. Guardrails & Approval Framework

### The Trust Taxonomy

| Action Category | Autonomy Level | Approval? | Examples |
|----------------|----------------|-----------|----------|
| **Read-only** | Full autonomy | No | Search Qdrant, read files, search GitHub, web research |
| **Create (internal)** | Full autonomy | No | Write to `/twin/outputs/`, update memory, store in Qdrant |
| **Create (external-draft)** | Autonomy + notify | Notify | Draft PR, draft email, draft document |
| **Create (external-publish)** | Requires approval | Yes | Push to main, send email, post publicly |
| **Modify (external)** | Requires approval | Yes | Edit GitHub issues, modify shared documents |
| **Delete** | Requires approval | Always | Delete files, close issues, remove Qdrant entries |
| **Financial / Legal** | Blocked | Always escalate | Any financial or legal action |
| **Value-sensitive** | Requires approval | Yes | Representing the user's position externally |

### Implementation

```python
AUTONOMOUS_TOOLS = {"qdrant-find", "read_file", "list_directory", "web_search"}
DRAFT_TOOLS = {"write_file", "qdrant-store", "create_branch"}
APPROVAL_TOOLS = {"create_pull_request", "send_message", "push_commits"}
BLOCKED_TOOLS = {"delete_file", "close_issue", "merge_pull_request"}
```

---

## 7. Remote Access & Messaging — Travel Deployment (April-May)

### Messaging Channel Evaluation

| Channel | Security | Bot API | Mobile UX | Verdict |
|---------|----------|---------|-----------|---------|
| **Telegram** | Cloud-encrypted (not E2E for bots) | Excellent — most mature | Excellent — lightweight | **Recommended** |
| **Discord** | Not E2E. Bearer token risk. | Good — rich embeds, slash commands | Good — heavier client | **Secondary** |
| **Signal** | E2E always. Strongest. | Poor — no official bot API | Excellent client, hacky bots | **Not for Phase 1** |
| **SMS/Twilio** | No encryption. SIM-swap risk abroad. | Good API, wrong medium | Universal but limited | **Ruled out** |

### Recommendation: Telegram Primary, Discord Secondary

Telegram wins: lightest mobile client (weak international connections), most mature bot API, webhook mode (no persistent connection needed), clean bot isolation, user ID allowlisting.

**Security hardening:** Bot token in env var (never code), allowlist the user's Telegram user ID, rate limiting, no sensitive data in message text (use references), all traffic via Tailscale tunnel.

### Deployment: Home Machine + Tailscale

| Option | Monthly Cost | Uptime | Security | Verdict |
|--------|-------------|--------|----------|---------|
| **Home + Tailscale** | $0 (free tier) | Depends on home power/internet | Excellent (WireGuard, no exposed ports) | **Recommended** |
| **VPS** | $5-24/mo | 99.9%+ | Good (must harden) | Fallback if home unreliable |

**Why Tailscale:** Handles NAT traversal automatically — critical for hotel WiFi, airport networks, foreign ISPs. Zero port forwarding, zero firewall config. Free Personal plan (100 devices, 3 users).

**Webhook routing:** Tailscale Funnel exposes a local port to the internet. One command, stable URL: `https://[machine-name].[tailnet-name].ts.net/webhook`.

### Full Remote Access Architecture

```
the user (abroad, phone/laptop)
    │
    ├── Telegram App ──→ Telegram API ──→ Webhook ──→ ┐
    └── Tailscale ──→ Direct SSH / Web UI ──→ ─────────┘
                                                        │
                                                        ▼
                ┌────────────────────────────────────────────┐
                │    the user's Home Machine (Tailscale)          │
                │                                              │
                │  ┌──────────────────┐                        │
                │  │  Twin Agent       │                        │
                │  │  (Python)         │                        │
                │  │                   │                        │
                │  │  Claude API       │                        │
                │  │  Memory Tool ─────│──→ /memories/ (local)  │
                │  │                   │                        │
                │  │  MCP Client ──────│──┬→ Qdrant (Docker)    │
                │  │                   │  ├→ Filesystem (local)  │
                │  │                   │  ├→ Web Search (Brave)  │
                │  │                   │  └→ Composio Rube MCP   │
                │  │                   │     ├─ GitHub            │
                │  │                   │     ├─ Gmail             │
                │  │  Telegram Bot ────│     └─ [earned toolkits] │
                │  │  (webhook)        │                        │
                │  └──────────────────┘                        │
                │                                              │
                │  ┌─────────────┐  ┌─────────────┐           │
                │  │ Ollama       │  │ /outputs/   │           │
                │  │ (Docker)     │  │ (local fs)  │           │
                │  │ Embeddings   │  └─────────────┘           │
                │  └─────────────┘                             │
                └────────────────────────────────────────────┘
```

### Pre-Departure Checklist

- [ ] Tailscale installed on home machine + phone + travel laptop
- [ ] Twin agent running as systemd service (auto-restart)
- [ ] Qdrant Docker container with `--restart unless-stopped`
- [ ] Ollama Docker container with restart policy
- [ ] Telegram bot created (BotFather), token secured
- [ ] Composio account configured, GitHub + Gmail authenticated
- [ ] Webhook endpoint tested end-to-end
- [ ] Tailscale Funnel configured and tested
- [ ] UPS on home machine if available
- [ ] Full workflow test from phone: message → twin → response
- [ ] Allowlist verification: only the user's Telegram ID accepted
- [ ] Health check endpoint for monitoring

---

## 8. MCP Integration Governance — The "Earn Your Slot" Framework

### Three Questions Before Any New Integration

**1. Does this serve a Phase 1 priority domain?** (Research, Development, Writing & Comms)

**2. Does it pass the 3-hour test?** Will it save ≥3 hours in its first month? Not hypothetically — point to a specific recurring task it eliminates.

**3. Can the twin already do this without it?** Claude has web search, file I/O, and code generation. Many "integrations" are just API calls the twin can make via existing tools.

### Integration Budget

**Hard cap: 5 active MCP server connections at Phase 1a. 8 at Phase 2.**

Current allocation (4 of 5): Qdrant, Filesystem, Web Search, Composio. Slot 5 reserved for friction-log-earned need.

For Composio specifically, the governance shifts to **"Earn Your Toolkit"** — same three gates, applied to which apps to authenticate rather than which servers to deploy.

### The Anti-Pattern

"I just spent 4 hours setting up an integration to automate a 15-minute monthly task." The Endeavor Evaluation Framework applies to integration decisions too.

---

## 9. Capability Gap Analysis

### What Phase 1a Achieves

| Capability | Target | Achievable? | How |
|-----------|--------|------------|-----|
| **Fidelity L2** | Understands preferences, patterns | ✅ | Two-layer memory + accumulated history |
| **Autonomy L1** | Completes defined tasks | ✅ | MCP tools + Claude reasoning |
| **Autonomy L2** | Decomposes ambiguous requests | ✅ | Decomposition protocol + memory |
| **Autonomy L2.5** | Scheduled proactive work | ✅ | Cron triggers, briefings, digests |
| **Cognitive Offload 3-5 hrs/wk** | Meaningful time savings | ✅ | Research, drafting, code review |
| **Value Alignment** | Maintains integrity | ✅ | System prompt + guardrails + frameworks |
| **Remote Access** | Mobile-friendly, secure | ✅ | Telegram + Tailscale |

### What Requires Phase 1b / Phase 2

| Capability | Why 1a Can't | What Would Enable It |
|-----------|-------------|---------------------|
| **Autonomy L3** — Notices work unprompted | No persistent runtime | Daemon architecture |
| **Multi-channel simultaneity** | Single adapter at a time | Channel multiplexing |
| **Real-time event processing** | Polling/cron only | Event-driven daemon |
| **Learning from implicit signals** | Requires continuous observation | Persistent monitoring |

### The Friction Log (Start Now)

```markdown
## Friction Log Entry
- **Date:**
- **Situation:** What were you trying to do?
- **Friction:** What couldn't the twin do?
- **Root Cause:** Invocation-only? Missing tool? Memory gap? Model limitation?
- **Would 1b solve this?** Yes/No/Partially — how?
```

Store in `/memories/meta/friction_log.md`. This becomes the requirements document for the June 1 Phase 1b reassessment.

---

## 10. Implementation Timeline (Revised)

Estimated effort: evenings/weekends. Total: ~20-30 hours over 4-5 weeks (compressed from 25-35 via Composio).

| Week | Focus | Deliverable | Hours |
|------|-------|-------------|-------|
| **Week 1** (Mar 3-9) | Core agent + Memory Tool | Python agent with Claude API, working memory file structure, basic conversation loop | 6-8 |
| **Week 2** (Mar 10-16) | Qdrant + Composio integration | Qdrant Docker + MCP server, Composio authenticated (GitHub + Gmail), basic end-to-end test | 4-6 |
| **Week 3** (Mar 17-23) | Telegram bot + remote access | Telegram webhook adapter, Tailscale setup, end-to-end remote testing | 5-7 |
| **Week 4** (Mar 24-30) | Orchestration + hardening | Cron triggers, file watcher, guardrails, monitoring | 4-6 |
| **Week 5** (Mar 31 - Apr 6) | Travel prep + stabilization | Full workflow testing from phone, UPS, systemd services | 3-5 |
| **Buffer** (Apr 7-13) | Fixes | Address issues from testing | As needed |

**v2 change:** Week 2 compressed (Composio replaces separate GitHub/Google server builds). Week 3 moved up — Telegram/remote access is the actual critical path for April.

---

## 11. Session 3 Decisions Summary

| Decision | Choice | Rationale |
|----------|--------|-----------|
| MCP Tier 3 (Aggregators) | Skip for Phase 1a | Too few servers to justify. Revisit Phase 2. |
| MCP Tier 4 (Platform) | Composio (free tier) | MIT OSS, Python+Anthropic SDK, dynamic tool loading, managed OAuth, 500+ apps |
| P0 servers | Qdrant + Filesystem + Web Search (self-hosted) | Core architecture stays local |
| P1 GitHub | Replaced by Composio | 792 tools, managed auth, ~2-3 hrs saved |
| P2 Google Drive / Email | Available via Composio | Authenticate when needed, zero build time |
| Composio vs Pipedream | Composio | Single endpoint, simpler agent integration, MIT, better free tier |
| Claude Code | Complementary for Development domain | Share Qdrant, leverage codebase-aware strengths |
| Orchestration | Python + cron + watchdog + Flask webhooks | Thin, sufficient for L1-L2, no extra deps |
| n8n | Replaced by Python layer | MCP handles integrations; Python handles triggers |
| Messaging | Telegram primary, Discord secondary | Best bot API, lightest mobile client, travel-optimized |
| Deployment | Home machine + Tailscale | Cheapest, simplest, data stays local |
| Webhook routing | Tailscale Funnel | Single command, stable URL, free |
| Guardrails | Tiered trust taxonomy | Autonomous / draft / approval / blocked |
| MCP governance | "Earn Your Slot" (servers) + "Earn Your Toolkit" (Composio apps) | 5-server cap, 3-question gate, monthly review |
| Timeline impact | ~10-15 hours saved from Composio | April target more achievable |

---

## 12. References & Implementation Resources

### MCP Protocol & Ecosystem

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R1 | Model Context Protocol — Official Specification | https://modelcontextprotocol.io | Protocol spec, server registry, transport definitions |
| R2 | MCP Server Registry (Official) | https://github.com/modelcontextprotocol/servers | Reference server implementations (filesystem, fetch, Brave search) |
| R3 | awesome-mcp-servers (punkpeye) | https://github.com/punkpeye/awesome-mcp-servers | Community catalog of MCP servers, organized by category |
| R4 | awesome-mcp-gateways (e2b-dev) | https://github.com/e2b-dev/awesome-mcp-gateways | Catalog of MCP gateway/aggregator products |

### Composio (Tier 4 Platform MCP — Slot 4)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R5 | Composio GitHub Repository | https://github.com/ComposioHQ/composio | MIT licensed, ~40K stars, Python+TypeScript SDKs |
| R6 | Composio MCP Server Directory | https://mcp.composio.dev/ | Browse 300+ app integrations, per-app tool listings |
| R7 | Composio MCP Quickstart (Single Toolkit) | https://docs.composio.dev/docs/mcp-quickstart | Setup guide for creating MCP servers per toolkit |
| R8 | Composio Pricing | https://composio.dev/pricing | Free tier: 1,000 calls/hr; Paid: $29/mo |
| R9 | Composio GitHub MCP Integration | https://mcp.composio.dev/github | 792 GitHub tools with managed OAuth |
| R10 | Composio Google Workspace MCP (community) | https://github.com/cfdude/composio-google-workspace | 84 specialized Google Workspace tools |
| R11 | Rube MCP Server (Composio) | https://composio.dev/blog/github-mcp-openai-agent-builder | Rube universal MCP server — dynamic tool loading across 500+ apps |
| R12 | Composio Startups Program | https://composio.dev/startups | $2K credits after free period |

### Pipedream (Tier 4 Alternative)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R13 | Pipedream MCP Documentation | https://pipedream.com/docs/connect/mcp | Per-app MCP servers, 2,800+ integrations |
| R14 | Pipedream MCP Portal | https://mcp.pipedream.com/ | Browse MCP servers by app |
| R15 | Pipedream Pricing | https://pipedream.com/pricing | Free: 10K invocations/mo; Basic: $29/mo |
| R16 | Pipedream Connect | https://pipedream.com/connect | Managed auth, MCP servers, agentic infrastructure |

### MetaMCP (Tier 3 Aggregator — Deferred)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R17 | MetaMCP GitHub Repository | https://github.com/metatool-ai/metamcp | Docker-based, namespace management, middleware |
| R18 | MetaMCP Documentation | https://docs.metamcp.com/en | Setup guide, client configuration, clustering |
| R19 | MetaMCP overview (SourceForge) | https://sourceforge.net/projects/metamcp.mirror/ | Feature summary and deployment guide |

### Qdrant (Deep Memory — Slot 1)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R20 | Qdrant Official Documentation | https://qdrant.tech/documentation/ | API reference, filtering, deployment |
| R21 | Qdrant MCP Server (Official) | https://github.com/qdrant/mcp-server-qdrant | `qdrant-store` and `qdrant-find` tools, FastEmbed |
| R22 | Qdrant Docker Quickstart | https://qdrant.tech/documentation/quickstart/ | Docker deployment in 2 commands |
| R23 | Qdrant Python Client | https://github.com/qdrant/qdrant-client | Python SDK for direct API access |

### Claude API & Memory Tool (Core Agent)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R24 | Anthropic API Documentation | https://docs.anthropic.com | Claude API, tool use, MCP client support |
| R25 | Claude Memory Tool (Beta) | https://docs.anthropic.com/en/docs/agents-and-tools/memory | Filesystem metaphor, CRUD operations, context management |
| R26 | Claude Context Window Management | https://docs.anthropic.com/en/docs/agents-and-tools/context-window | Context editing + compaction for long-running agents |
| R27 | Claude MCP Connector (Beta) | https://docs.anthropic.com/en/docs/agents-and-tools/mcp | Native MCP client in Claude API |
| R28 | Claude Code SDK | https://docs.anthropic.com/en/docs/claude-code | Subagents, CLAUDE.md, tool delegation |

### Embedding Models (Ollama — Self-Hosted)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R29 | Ollama Official | https://ollama.com | Local LLM serving, embedding model support |
| R30 | nomic-embed-text (Ollama) | https://ollama.com/library/nomic-embed-text | 137M params, 768 dims, CPU-friendly |
| R31 | BGE-M3 | https://huggingface.co/BAAI/bge-m3 | 568M params, 1024 dims, 100+ languages, MTEB ~63.0 |
| R32 | Qwen3 Embedding Models | https://huggingface.co/Qwen | 0.6B and 4B variants, Apache 2.0, instruction-aware |
| R33 | MTEB Leaderboard | https://huggingface.co/spaces/mteb/leaderboard | Embedding model benchmark comparisons |

### Telegram Bot (Messaging — Primary)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R34 | Telegram Bot API | https://core.telegram.org/bots/api | Official bot API documentation |
| R35 | BotFather | https://t.me/botfather | Bot creation and token management |
| R36 | python-telegram-bot | https://github.com/python-telegram-bot/python-telegram-bot | Python SDK, async support, webhook mode |

### Tailscale (Remote Access)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R37 | Tailscale | https://tailscale.com | WireGuard-based mesh VPN, free personal plan |
| R38 | Tailscale Funnel | https://tailscale.com/kb/1223/funnel | Expose local services to internet via Tailscale |
| R39 | Tailscale Docker Guide | https://tailscale.com/kb/1282/docker | Running Tailscale alongside Docker containers |

### Agent Frameworks (Evaluated, Deferred)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R40 | LangGraph | https://github.com/langchain-ai/langgraph | 24.7K stars, graph-based stateful agents. Phase 2 candidate. |
| R41 | LangSmith | https://smith.langchain.com | Observability/tracing for LangGraph agents |
| R42 | CrewAI | https://www.crewai.com/ | Role-based multi-agent, lower learning curve. Phase 2 alternative. |
| R43 | Microsoft AutoGen | https://github.com/microsoft/autogen | Conversational multi-agent, async support |
| R44 | OpenAI Agents SDK | https://github.com/openai/openai-agents-python | Lightweight, provider-agnostic, TypeScript+Python |

### Phase 1b Candidates (Deferred to June 1 Checkpoint)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R45 | Nanobot (HKUDS) | https://github.com/HKUDS/nanobot | ~4K lines Python, MCP support, "Agent Kernel" vision |
| R46 | OpenClaw | https://github.com/openclaw/openclaw | 430K+ stars, founder departed Feb 15. Foundation governance. |
| R47 | NanoClaw | (search GitHub) | Security-first, container isolation, Anthropic Agent SDK |
| R48 | PicoClaw (Sipeed) | (search GitHub) | Go, <10MB RAM, edge/embedded focus |

### Workflow Orchestration (n8n Replaced)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R49 | n8n | https://github.com/n8n-io/n8n | ~45K stars, self-hostable. Replaced by Python layer for Phase 1a. |
| R50 | Python watchdog | https://github.com/gorakhargosh/watchdog | File system event monitoring library |
| R51 | FastAPI | https://fastapi.tiangolo.com | Async Python web framework for webhook receiver |

### Vector DB Alternatives (Evaluated, Not Selected)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R52 | ChromaDB | https://github.com/chroma-core/chroma | ~14K stars, simplest setup. Skipped — Qdrant preferred for Docker-native deployment. |
| R53 | Weaviate | https://github.com/weaviate/weaviate | ~11K stars, hybrid search, knowledge graph capabilities |
| R54 | Pinecone | https://www.pinecone.io | Fully managed, enterprise. Overkill for personal use. |
| R55 | pgvector | https://github.com/pgvector/pgvector | ~13K stars, Postgres extension. Viable if consolidating on Postgres. |

### Personal AI Platforms (Evaluated, Not Selected)

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R56 | Personal.ai | https://www.personal.ai | Memory-first personal AI. Proprietary, walled garden. |
| R57 | Viven.ai | https://viven.ai | Enterprise digital twin. Wrong audience. |
| R58 | AI Twin | (various) | Privacy-first "Personal OS." Too early to build on. |

### Research & Curation Sources

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R59 | awesome-ai-agents (e2b-dev) | https://github.com/e2b-dev/awesome-ai-agents | Comprehensive agent catalog |
| R60 | MCP Gateway comparison (Composio) | https://composio.dev/blog/best-mcp-gateway-for-developers | 10 gateways evaluated |
| R61 | MCP Gateway self-hosted guide (MintMCP) | https://www.mintmcp.com/blog/mcp-gateways-self-hosted-deployments | 10+ solutions for 2026, deployment complexity assessment |
| R62 | Hosted MCP platforms comparison (Composio) | https://composio.dev/blog/hosted-mcp-platforms | Composio vs alternatives for production |
| R63 | Smithery alternatives comparison | https://composio.dev/blog/smithery-alternative | Platform landscape overview |
| R64 | Pipedream MCP deep dive (skywork.ai) | https://skywork.ai/skypage/en/pipedream-mcp-server-ai-guide-tools/ | Feature comparison with Composio |
| R65 | Ollama vs vLLM benchmarks | https://like2byte.com/ollama-vs-vllm-local-benchmarks-2026/ | Local model serving comparison |
| R66 | Open WebUI overview | https://www.glukhov.org/post/2026/01/open-webui-overview-quickstart-and-alternatives/ | Backend-agnostic web UI for Ollama/vLLM |
| R67 | Neo4j alternatives (Memgraph) | https://memgraph.com/blog/neo4j-alternative-what-are-my-open-source-db-options | Open-source graph DB options |
| R68 | Workflow orchestration comparison | https://www.bytebase.com/blog/top-open-source-workflow-orchestration-tools/ | Tool landscape overview |
| R69 | MCP Aggregators deep dive (DeepWiki) | https://deepwiki.com/punkpeye/awesome-mcp-servers/3.1-aggregators | Architecture patterns for aggregation |
| R70 | MCP server hosting comparison (mcpevals.io) | https://www.mcpevals.io/blog/best-mcp-server-hosting-companies | Platform comparison with pricing |
| R71 | PulseMCP — Pipedream server profile | https://www.pulsemcp.com/servers/pipedream | Usage stats and server.json |
| R72 | MetaMCP complete guide (DecisionCrafters) | https://www.decisioncrafters.com/metamcp-the-complete-guide-to-mcp-aggregation-orchestration-and-gateway-management/ | Architecture, multi-tenancy, middleware |

### Underlying Model References

| Ref | Resource | URL | Notes |
|-----|----------|-----|-------|
| R73 | Claude model family | https://docs.anthropic.com/en/docs/about-claude/models | Opus 4.6, Sonnet 4.5, Haiku 4.5 specs and pricing |
| R74 | OpenAI models | https://platform.openai.com/docs/models | GPT-5.2, GPT-5 specs |
| R75 | Google Gemini | https://ai.google.dev/gemini-api | Gemini 3 Pro, 1M context |
| R76 | DeepSeek V3 | https://github.com/deepseek-ai | Near-frontier at fraction of cost |

---

**Status:** Session 3 complete (v2 with Composio integration).  
**Next:** Session 4 — Cost projections (updated for Composio free tier), model routing economics, build-vs-buy final analysis, Phase 1-3 total cost of ownership.