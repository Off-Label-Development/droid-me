# Digital Twin — Build Bible v1.1

**Purpose:** Single reference document for the build phase. All research justification stripped. Only what you need to execute.  
**Date:** March 5, 2026 (v1.0) | March 28, 2026 (v1.1)  
**Timeline:** Weeks 1-5 (Mar 3 – Apr 6) + buffer week  
**Budget:** $13-38/month (Phase 1a)  
**v1.1 Changes:** Weeks 1-3 completed. Actual implementation details replace skeleton code. macOS-specific Tailscale notes. Telegram uses httpx (not python-telegram-bot). Admin commands (/reload, /clear, /help) via Telegram. Updated file structure, .env, and timeline.

---

## 1. Architecture at a Glance

```
┌──────────────────────────────────────────────────────────────────┐
│                     NICH'S HOME MACHINE                          │
│                       (Tailscale mesh)                           │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                    TWIN AGENT (Python)                    │    │
│  │                                                           │    │
│  │   ┌────────────────┐    ┌──────────────────────────┐     │    │
│  │   │  DISPATCHER     │    │  SYSTEM PROMPT            │     │    │
│  │   │                 │    │  + Identity/values         │     │    │
│  │   │  Classify task  │    │  + Communication style     │     │    │
│  │   │  Route to model │    │  + Active project context  │     │    │
│  │   │  Load memory    │    │  + Domain routing rules    │     │    │
│  │   └───────┬─────────┘    └──────────────────────────┘     │    │
│  │           │                                                │    │
│  │           ▼                                                │    │
│  │   ┌────────────────────────────────────────────────┐      │    │
│  │   │              CLAUDE API                         │      │    │
│  │   │  Haiku 4.5  │  Sonnet 4.5  │  Opus 4.6        │      │    │
│  │   │  (routing)   │  (workhorse)  │  (deep reasoning)│      │    │
│  │   └──────────────┴──────────────┴──────────────────┘      │    │
│  │           │                                                │    │
│  │           ▼                                                │    │
│  │   ┌────────────────────────────────────────────────┐      │    │
│  │   │              MCP TOOLS (5 slots)                │      │    │
│  │   │                                                 │      │    │
│  │   │  [1] Qdrant MCP ──→ Deep memory retrieval      │      │    │
│  │   │  [2] Filesystem MCP ──→ Read/write files       │      │    │
│  │   │  [3] Tavily MCP ──→ Web search                 │      │    │
│  │   │  [4] Composio Rube MCP ──→ GitHub/Gmail/Drive  │      │    │
│  │   │  [5] Reserved (friction log earns it)           │      │    │
│  │   └────────────────────────────────────────────────┘      │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ Qdrant       │  │ Ollama       │  │ Working Memory       │  │
│  │ (Docker)     │  │ (Docker)     │  │ /memories/ (local)   │  │
│  │ port 6333    │  │ Embeddings   │  │                      │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ TRIGGERS                                                   │  │
│  │  Cron (morning briefing, weekly digest)                    │  │
│  │  File watcher (watchdog → /twin/inbox/)                    │  │
│  │  Webhook receiver (Flask/FastAPI → GitHub events)          │  │
│  │  Telegram bot (primary human interface)                    │  │
│  └──────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
         ▲                              ▲
         │ Tailscale (encrypted)        │ Tailscale Funnel (webhooks)
         │                              │
    the user (phone/laptop)           Telegram API / GitHub webhooks
```

---

## 2. Component Build Specs

### 2.1 Python Agent Core

**What:** The orchestrator — receives triggers, loads memory, routes to the right model, calls MCP tools, delivers output.

**Phase 1a approach:** No agentic framework. Pure Python + Anthropic SDK + a while loop. The agent loop is ~50 lines. LangGraph, CrewAI, LangChain, and Google ADK were evaluated and deferred — the L1-L2 pattern is too simple to justify framework overhead.

**Phase 2 upgrade path:** LangGraph is the documented candidate when the twin needs parallel tool execution, branching logic, checkpointing, or multi-agent coordination. To keep that transition clean, observe these seams during development:

```
FRAMEWORK-READY ARCHITECTURE NOTES
─────────────────────────────────────────────────────────
1. KEEP STATE EXTERNAL. Never store conversation state in 
   Python globals or class attributes. All state lives in:
   - Working memory files (read at invocation start)
   - Qdrant (queried per invocation)
   - Pending actions on disk
   LangGraph manages state via its own StateGraph object. 
   If your state is already external, migration is a 
   lift-and-shift, not a rewrite.

2. KEEP THE TOOL INTERFACE GENERIC. Tools should be plain 
   functions with typed inputs/outputs — not Anthropic-
   specific. LangGraph and LangChain both wrap tools as 
   callables with schemas. If your MCP execution layer is 
   a clean function:
     async def execute_tool(name: str, args: dict) -> str
   ...it slots into any framework's tool node.

3. KEEP MODEL CALLS BEHIND THE ABSTRACTION. The 
   ModelClient in Section 2.2 isolates the Anthropic SDK.
   LangGraph uses ChatModel interfaces. When you migrate, 
   you replace ModelClient internals — agent logic and 
   tools don't change.

4. KEEP THE AGENT LOOP SEPARABLE. The core loop (call 
   model → process tool calls → feed results back) should 
   live in one function, not spread across files. LangGraph 
   replaces this loop with a graph of nodes. One function 
   to replace = clean migration. Spread across 5 files = 
   painful migration.

5. KEEP MEMORY LOADING AS A DISTINCT STEP. Don't inline 
   memory queries inside the agent loop. Load context 
   before the loop starts, pass it in as a dict. In 
   LangGraph, this becomes a "context loading" node at the 
   start of the graph.
─────────────────────────────────────────────────────────
```

**Stack:**
- Python 3.12+
- `anthropic` SDK (pip install anthropic)
- `flask` for webhook receiver
- `httpx` for Telegram Bot API calls (installed via anthropic SDK dependency)
- `watchdog` for file system monitoring (Week 4)
- `qdrant-client` for deep memory
- `python-dotenv` for .env loading

**Key files (actual, as of Week 3):**
```
droid-me/
├── twin/
│   ├── __init__.py
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── main.py              # Entry point, CLI conversation loop
│   │   ├── dispatcher.py         # ModelClient + model routing logic
│   │   ├── memory_loader.py      # Load working memory files → system prompt
│   │   ├── system_prompt.py      # Builds the full system prompt
│   │   ├── tool_registry.py      # Trust taxonomy (classify, should_proceed)
│   │   ├── tools_qdrant.py       # qdrant_search, qdrant_upsert (direct, not MCP)
│   │   ├── tools_tavily.py       # tavily_search, tavily_extract (direct)
│   │   └── tools_filesystem.py   # fs_read, fs_write, fs_list (direct)
│   ├── interfaces/
│   │   ├── __init__.py
│   │   └── telegram_bot.py       # Telegram webhook adapter (httpx, not python-telegram-bot)
│   ├── triggers/
│   │   ├── __init__.py
│   │   ├── webhook_server.py     # Flask app on :8443 (Telegram + health + admin)
│   │   └── setup_webhook.py      # One-time Telegram webhook registration
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py           # Model names, paths, limits, .env loading
│   ├── memories/                  # Working memory (loaded into system prompt)
│   │   ├── identity/
│   │   ├── active/
│   │   ├── knowledge/
│   │   └── meta/
│   ├── outputs/
│   ├── inbox/
│   └── scratch/
├── docs/
│   ├── build-bible.md
│   ├── builder-profile.md
│   └── telegram_setup.md
├── docker-compose.yml             # Qdrant + Ollama
├── .env                           # API keys (NEVER committed)
├── .gitignore
└── requirements.txt
```

**Environment variables needed (.env):**
```
ANTHROPIC_API_KEY=sk-ant-...
TAVILY_API_KEY=tvly-...
COMPOSIO_API_KEY=...
COMPOSIO_MCP_URL=...
TELEGRAM_BOT_TOKEN=...
TELEGRAM_ALLOWED_USER_ID=...
TELEGRAM_WEBHOOK_SECRET=...          # Generated by setup_webhook.py (64-char hex)
```

---

### 2.2 Model Routing Dispatcher

```python
# dispatcher.py

from enum import Enum

class ModelTier(Enum):
    HAIKU = "claude-haiku-4-5-20251001"
    SONNET = "claude-sonnet-4-5-20250929"
    OPUS = "claude-opus-4-6"

def route_task(task_type: str, complexity: str = "normal") -> ModelTier:
    """Route to cheapest sufficient model."""
    
    # Haiku: classification, routing, simple extraction
    if task_type in ("classify", "route", "extract_simple", "summarize_short"):
        return ModelTier.HAIKU
    
    # Opus: deep reasoning, architecture, strategy, multi-step analysis
    if task_type in ("architecture", "strategy", "debug_complex", "analysis_deep"):
        return ModelTier.OPUS
    
    # Opus: anything flagged as complex
    if complexity == "complex":
        return ModelTier.OPUS
    
    # Sonnet: everything else (default workhorse)
    return ModelTier.SONNET

def route_for_batch() -> ModelTier:
    """Scheduled batch jobs always use Sonnet via Batch API."""
    return ModelTier.SONNET
```

**Expected cost distribution:** Haiku ~5% of spend, Sonnet ~64%, Opus ~31%.

---

### 2.3 Working Memory — File Structure

Create this on disk at `/twin/memories/`:

```
/twin/memories/
├── identity/
│   ├── profile.md              # Who the user is, values, archetype
│   ├── communication.md        # Style: direct, concise, bold yet tender
│   └── ventures.md             # Active ventures + current status
├── active/
│   ├── current_projects.md     # What's in flight right now
│   ├── decisions_log.md        # Recent decisions + rationale
│   └── task_queue.md           # Pending items, priorities
├── knowledge/
│   ├── tech_preferences.md     # Tools, languages, patterns
│   ├── frameworks.md           # Endeavor Eval, Capability Framework, etc.
│   └── domain_context.md       # Key facts per venture domain
└── meta/
    ├── feedback_log.md         # Corrections from the user
    ├── interaction_patterns.md # What works in collaboration
    └── friction_log.md         # Phase 1b requirements gathering
```

The twin reads this directory at conversation start. Claude Memory Tool operations (create, view, str_replace, insert, delete, rename) execute against these files.

---

### 2.4 Deep Memory — Qdrant

**Docker Compose (include in docker-compose.yml):**
```yaml
services:
  qdrant:
    image: qdrant/qdrant:latest
    ports:
      - "127.0.0.1:6333:6333"    # Localhost only — not exposed to LAN
      - "127.0.0.1:6334:6334"
    volumes:
      - ./qdrant_data:/qdrant/storage
    restart: unless-stopped

  ollama:
    image: ollama/ollama:latest
    ports:
      - "127.0.0.1:11434:11434"  # Localhost only
    volumes:
      - ./ollama_data:/root/.ollama
    restart: unless-stopped
```

**After first start, pull the embedding model:**
```bash
docker exec -it ollama ollama pull nomic-embed-text
```

**Qdrant collection schema:**
```python
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

client = QdrantClient(host="localhost", port=6333)

client.create_collection(
    collection_name="twin_knowledge",
    vectors_config=VectorParams(
        size=768,          # nomic-embed-text dimensions
        distance=Distance.COSINE,
    ),
)
```

**Payload schema per point:**
```python
{
    "content": str,          # The text chunk
    "source": str,           # "obsidian" | "conversation" | "research" | "code" | "decision"
    "domain": str,           # "supply_chain" | "healthcare" | "investment" | "general"
    "created_at": str,       # ISO datetime
    "updated_at": str,       # ISO datetime
    "tags": list[str],       # Flexible tagging
    "confidence": float,     # 0-1, how current is this?
    "owner_endorsed": bool,   # Explicitly validated?
}
```

**Embedding function:**
```python
import requests

def embed(text: str) -> list[float]:
    """Generate embedding via Ollama."""
    response = requests.post(
        "http://localhost:11434/api/embeddings",
        json={"model": "nomic-embed-text", "prompt": text}
    )
    return response.json()["embedding"]
```

**Chunking targets:** 200-500 tokens per chunk. Split by heading (Obsidian), by function/class (code), by decision (logs), by section (research).

---

### 2.5 MCP Server Setup

**Slot 1 — Qdrant MCP (official):**
```bash
# Runs alongside Qdrant Docker container
pip install qdrant-mcp  # or clone from github.com/qdrant/mcp-server-qdrant
```

**Slot 2 — Filesystem MCP (reference):**
```bash
npx -y @anthropic/mcp-filesystem --root /twin/
```

**Slot 3 — Tavily MCP (zero deployment — remote URL):**
```
https://mcp.tavily.com/mcp/?tavilyApiKey=YOUR_KEY
```
Or local:
```bash
npx -y tavily-mcp@latest
# Requires TAVILY_API_KEY env var
```

**Slot 4 — Composio Rube MCP:**
```bash
pip install composio
composio login
composio add github    # OAuth flow
composio add gmail     # OAuth flow
composio add googleDrive  # When needed
```

**Slot 5 — Reserved.** Earned by friction log only.

---

### 2.6 Telegram Bot

**Implementation note:** Uses raw `httpx` calls to the Telegram Bot API instead of `python-telegram-bot`. Fewer dependencies, more control over the webhook/approval flow, and `httpx` is already installed as an `anthropic` SDK dependency.

**Create the bot:**
1. Message @BotFather on Telegram
2. `/newbot` → name it (e.g., "user_twin_bot")
3. Save the token → `TELEGRAM_BOT_TOKEN` in .env
4. Get your user ID via @userinfobot → `TELEGRAM_ALLOWED_USER_ID` in .env
5. Register commands with BotFather via `/setcommands`:
   ```
   start - Check twin status
   status - System info
   reload - Reload memory and clear history
   clear - Clear conversation history
   help - List commands
   ```

**Architecture:**
- `telegram_bot.py` — handles incoming updates, user allowlisting, message splitting, admin commands (/status, /reload, /clear, /help), approval flow scaffolding
- `webhook_server.py` — Flask app on port 8443, bridges sync Flask ↔ async Telegram calls, hosts /telegram, /health, /clear, /reload endpoints
- `setup_webhook.py` — one-time script to register Tailscale Funnel URL with Telegram and generate webhook secret

**Admin commands (available via Telegram and curl):**

| Command | Telegram | curl | Effect |
|---------|----------|------|--------|
| Status | `/status` | `GET /health` | Agent info, pending approvals |
| Reload | `/reload` | `POST /reload` | Re-read memory files, rebuild system prompt, clear history |
| Clear | `/clear` | `POST /clear` | Clear conversation history only |
| Help | `/help` | — | List available commands |

**Key design note:** `/reload` clears conversation history because the old messages were generated against a stale system prompt. If you only want to clear history without refreshing memory, use `/clear`.

**Webhook mode** (not polling — better for always-on). Flask receives POSTs from Telegram via Tailscale Funnel on port 8443.

---

### 2.7 Tailscale + Remote Access

**Install (macOS):**

Tailscale on Mac installs as a GUI app (App Store or website). The CLI lives inside the app bundle:
```bash
# Add alias for CLI access
echo 'alias tailscale="/Applications/Tailscale.app/Contents/MacOS/Tailscale"' >> ~/.zshrc
source ~/.zshrc

# Join your tailnet (or sign in via menu bar icon)
tailscale up
```

**Enable Funnel (exposes webhook to internet):**
```bash
# Background mode — persists after terminal closes
tailscale funnel --bg 8443
# → Gives you: https://your-machine.your-tailnet.ts.net/

# Verify it's active
tailscale funnel status

# Turn off Funnel
tailscale funnel off
```

**macOS notes:**
- No `sudo` needed — the Tailscale app already has system privileges
- Use `--bg` flag so Funnel persists; without it, Funnel stops on Ctrl+C
- Funnel URL has no port number — use `https://machine.tailnet.ts.net/health` not `:8443`

**Install (Linux):**
```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
sudo tailscale funnel 8443
```

**Install on phone + travel laptop too.** All devices on same Tailnet see each other directly. Phone needs Tailscale only for direct mesh access (SSH, Qdrant, admin), not for Telegram which routes through Funnel.

---

## 3. Trust Taxonomy (Guardrails)

### How MCP Tools Work

Your agent connects to MCP servers at startup. Each server advertises its available tools (name, description, input schema). Claude decides which tools to call during a conversation. Your agent executes the call via MCP, returns the result to Claude. The agent is the middleman — Claude reasons, MCP servers execute, your code orchestrates.

```
You → Claude: "Check my open PRs"
     + tools: [GITHUB_LIST_PULL_REQUESTS, qdrant_search, tavily-search, ...]

Claude → You: tool_use: GITHUB_LIST_PULL_REQUESTS(owner="user", repo="twin")

You → MCP (Composio) → GitHub API → result

You → Claude: tool_result: [{title: "Fix memory loader", status: "open"}]

Claude → You: "You have one open PR: 'Fix memory loader'..."
```

### Tool Permission Framework

Actual tool names are discovered from MCP servers at runtime — they vary by server (Composio uses verbose uppercase like `GITHUB_CREATE_PULL_REQUEST`, Qdrant uses shorter names like `qdrant_search`, Tavily uses `tavily-search`). Rather than hardcoding every name, classify tools by **what they do** using verb patterns, with manual overrides for tools that need special handling.

```python
# tool_registry.py

from typing import Optional

# ──────────────────────────────────────────────────
# MANUAL OVERRIDES — Curated tools with explicit 
# trust levels. These take priority over pattern 
# matching. Use when auto-classification gets it 
# wrong, or when you want to lock down a tool that
# patterns would otherwise permit.
# ──────────────────────────────────────────────────

TOOL_OVERRIDES: dict[str, str] = {
    # Composio GitHub — "create_issue" contains "create" which
    # patterns would flag as draft_notify. But reading context 
    # and filing an issue is low-risk, so we promote it.
    "GITHUB_CREATE_ISSUE": "autonomous",
    
    # Composio Gmail — "get" pattern would mark this autonomous,
    # but fetching full email bodies could leak sensitive content
    # into Claude's context. Require notification.
    "GMAIL_GET_EMAIL_BODY": "draft_notify",
    
    # Qdrant — deleting vectors is destructive, but the pattern
    # matcher already catches "delete". Override here to be 
    # explicit about intent, not just rely on pattern luck.
    "qdrant_delete_points": "blocked",
    
    # Composio GitHub — "close" pattern catches this, but 
    # explicitly blocking it documents the decision.
    "GITHUB_CLOSE_ISSUE": "blocked",
    
    # Example: a tool you're testing that you want gated 
    # until you trust it, regardless of its verb
    # "SOME_NEW_TOOL": "approval_required",
}

# ──────────────────────────────────────────────────
# PATTERN-BASED CLASSIFICATION — Fallback for tools
# without a manual override. Matches on verb/action
# keywords in the tool name.
# ──────────────────────────────────────────────────

PERMISSION_PATTERNS = {
    "autonomous": [
        # Read-only operations — always safe
        lambda name: "search" in name.lower(),
        lambda name: "find" in name.lower(),
        lambda name: "list" in name.lower(),
        lambda name: "get" in name.lower(),
        lambda name: "read" in name.lower(),
        lambda name: name.lower().startswith("tavily"),
    ],
    "draft_notify": [
        # Create internal content — safe but tracked
        lambda name: "write_file" in name.lower(),
        lambda name: "upsert" in name.lower(),
        lambda name: "create_branch" in name.lower(),
        lambda name: "create_issue" in name.lower(),
    ],
    "approval_required": [
        # External-facing actions — need the user's approval
        lambda name: "send" in name.lower(),
        lambda name: "create_pull" in name.lower(),
        lambda name: "comment" in name.lower(),
        lambda name: "push" in name.lower(),
        lambda name: "post" in name.lower(),
        lambda name: "publish" in name.lower(),
        lambda name: "reply" in name.lower(),
    ],
    "blocked": [
        # Destructive or sensitive — never autonomous
        lambda name: "delete" in name.lower(),
        lambda name: "merge" in name.lower(),
        lambda name: "close" in name.lower(),
        lambda name: "remove" in name.lower(),
    ],
}

# ──────────────────────────────────────────────────
# CLASSIFICATION ENGINE
# ──────────────────────────────────────────────────

def classify_tool(tool_name: str) -> str:
    """Classify a tool into a trust level.
    
    Priority:
      1. Manual override (TOOL_OVERRIDES)
      2. Pattern match (PERMISSION_PATTERNS)
      3. Default: approval_required (safe fallback)
    """
    # 1. Check manual overrides first
    if tool_name in TOOL_OVERRIDES:
        return TOOL_OVERRIDES[tool_name]
    
    # 2. Fall back to pattern matching
    for level, patterns in PERMISSION_PATTERNS.items():
        if any(p(tool_name) for p in patterns):
            return level
    
    # 3. Unknown tools default to requiring approval
    return "approval_required"


def should_proceed(tool_name: str) -> tuple[bool, Optional[str]]:
    """Check if a tool call can proceed without human approval.
    
    Returns:
        (can_proceed, message)
        - (True, None) — execute immediately
        - (True, notification) — execute and notify the user
        - (False, prompt) — ask the user via Telegram first
    """
    level = classify_tool(tool_name)
    
    if level == "autonomous":
        return True, None
    elif level == "draft_notify":
        return True, f"FYI: Twin used {tool_name}"
    elif level == "approval_required":
        return False, f"Twin wants to call {tool_name}. Approve?"
    else:  # blocked
        return False, None  # Don't even ask — refuse


# ──────────────────────────────────────────────────
# DISCOVERY — Run once per MCP server connection to
# review classifications. Adjust overrides as needed.
# ──────────────────────────────────────────────────

def audit_tools(tools: list) -> None:
    """Print classification for all discovered tools.
    Run this when connecting a new MCP server to review
    and catch any misclassifications."""
    print(f"\n{'LEVEL':20s} | {'SOURCE':10s} | TOOL NAME")
    print("-" * 65)
    for tool in tools:
        level = classify_tool(tool.name)
        source = "override" if tool.name in TOOL_OVERRIDES else "pattern"
        if level == "approval_required" and tool.name not in TOOL_OVERRIDES:
            source = "DEFAULT"  # Flag unknown tools for review
        print(f"  {level:20s} | {source:10s} | {tool.name}")
```

### Audit Output Example

When you connect Composio + Qdrant + Tavily in Week 2, run `audit_tools()` to verify:

```
LEVEL                | SOURCE     | TOOL NAME
-----------------------------------------------------------------
  autonomous           | override   | GITHUB_CREATE_ISSUE
  autonomous           | pattern    | GITHUB_LIST_PULL_REQUESTS
  autonomous           | pattern    | GITHUB_GET_FILE_CONTENT
  autonomous           | pattern    | GMAIL_SEARCH_EMAILS
  draft_notify         | override   | GMAIL_GET_EMAIL_BODY
  autonomous           | pattern    | tavily-search
  autonomous           | pattern    | tavily-extract
  autonomous           | pattern    | qdrant_search
  draft_notify         | pattern    | qdrant_upsert
  approval_required    | pattern    | GITHUB_CREATE_PULL_REQUEST
  approval_required    | pattern    | GMAIL_SEND_EMAIL
  blocked              | override   | qdrant_delete_points
  blocked              | override   | GITHUB_CLOSE_ISSUE
  approval_required    | DEFAULT    | SOME_UNEXPECTED_NEW_TOOL
```

Review the list. Any tool showing `DEFAULT` as source is unknown — decide whether to add a pattern or an explicit override. The goal: no surprises about what the twin can do autonomously.

### Override Workflow

When you encounter a misclassification:

1. **Too restrictive** (pattern says `approval_required` but the tool is safe): Add to `TOOL_OVERRIDES` with a lower level and a comment explaining why
2. **Too permissive** (pattern says `autonomous` but the tool has side effects): Add to `TOOL_OVERRIDES` with a higher level
3. **New verb pattern** (multiple tools from a new server share an action word): Add a new lambda to `PERMISSION_PATTERNS`

The overrides file becomes a living document of your trust decisions — a security audit trail.

---

## 4. Trigger Patterns

| Trigger | Mechanism | Setup |
|---------|-----------|-------|
| **Morning briefing** | `cron` → `python cron_tasks.py briefing` | `0 6 * * * /path/to/cron_tasks.py briefing` |
| **Weekly digest** | `cron` → `python cron_tasks.py digest` | `0 8 * * 1 /path/to/cron_tasks.py digest` |
| **File processing** | `watchdog` on `/twin/inbox/` | Started via systemd alongside agent |
| **GitHub webhooks** | Flask endpoint, Tailscale Funnel | Configure in repo Settings → Webhooks |
| **Direct message** | Telegram bot | Always-on via systemd |

---

## 5. Output Routing

| Domain | Output Type | Destination |
|--------|-------------|-------------|
| Research | Reviews, analysis, scouting | `/twin/outputs/research/` + Qdrant |
| Development | Code, architecture | GitHub (Composio) |
| Writing | Proposals, docs, emails | `/twin/outputs/writing/` or Gmail (Composio) |
| Operations | Tasks, updates | Working memory + Telegram |
| Meta | Summaries, decisions | Working memory + Qdrant |

---

## 6. Week-by-Week Build Checklist

### Week 1 (Mar 3-9) — Core Agent + Memory | ✅ COMPLETE

- [x] Project scaffolding: create `/twin/` directory structure
- [x] `docker-compose.yml` with Qdrant + Ollama, `docker compose up -d`
- [x] Pull `nomic-embed-text`: `docker exec ollama ollama pull nomic-embed-text`
- [x] Create Qdrant collection (`twin_knowledge`, 768 dims, cosine)
- [x] `.env` file with `ANTHROPIC_API_KEY`
- [x] Basic `main.py`: send a message to Claude API, get response
- [x] `dispatcher.py`: model routing (Haiku/Sonnet/Opus) + ModelClient abstraction
- [x] `memory_loader.py`: read `/twin/memories/` directory, inject into system prompt
- [x] Seed working memory: populate `identity/`, `active/`, `knowledge/` with initial content
- [x] Basic conversation loop: input → load memory → route model → call API → print response
- [x] **Done:** Multi-turn CLI conversation with working memory loaded

### Week 2 (Mar 10-16) — Qdrant + Composio | ✅ COMPLETE

- [x] Qdrant tools implemented as direct Python functions (`tools_qdrant.py`)
- [x] Filesystem tools implemented as direct Python functions (`tools_filesystem.py`)
- [x] Test: twin can search Qdrant and read/write files
- [x] Embed + index seed documents (build-bible, builder-profile, capability-framework, session-4-cost-analysis)
- [x] Tavily tools implemented as direct Python functions (`tools_tavily.py`)
- [x] Test: twin can web search via Tavily
- [x] Composio account created, GitHub + Gmail + Google Calendar + Google Drive authenticated
- [x] Composio Rube MCP connected to agent via `client.beta.messages.create()` with MCP servers
- [x] Test: twin can list GitHub PRs and read Gmail
- [x] **Done:** All 4 MCP slots operational, end-to-end test passes

**Implementation note:** Qdrant, Tavily, and Filesystem tools are direct Python functions (not MCP servers). This was a pragmatic choice — faster to implement, easier to debug, same interface for Claude. Composio is the only actual MCP server connection (via `mcp_servers` parameter). The tool interface is generic enough that migrating to MCP servers later is a lift-and-shift.

**Composio trust gap (friction logged):** Rube MCP executes server-side — `process_response()` never sees MCP tool calls. Trust taxonomy cannot intercept Composio tools. Current mitigation: allowlist read-only tools only in `build_mcp_servers()`. Write tools (GMAIL_SEND_EMAIL, GITHUB_CREATE_PULL_REQUEST) excluded until approval flow is wired.

**Composio allowlist (current):**
```python
"allowed_tools": [
    "COMPOSIO_SEARCH_TOOLS", "COMPOSIO_GET_TOOL_SCHEMAS", "COMPOSIO_MULTI_EXECUTE_TOOL",
    "GITHUB_LIST_PULL_REQUESTS", "GITHUB_GET_FILE_CONTENT",
    "GITHUB_LIST_REPOSITORIES", "GITHUB_GET_AN_ISSUE",
    "GMAIL_FETCH_EMAILS", "GMAIL_SEARCH_EMAILS",
    "GOOGLEDRIVE_LIST_FILES",
    "GOOGLECALENDAR_LIST_EVENTS",
]
```

### Week 3 (Mar 17-28) — Telegram + Remote Access | ✅ COMPLETE (delayed, completed Mar 28)

- [x] Telegram bot created via BotFather, token saved
- [x] `telegram_bot.py`: webhook adapter using httpx (not python-telegram-bot)
- [x] User ID allowlisting implemented (silent reject for unauthorized users)
- [x] Admin commands: /start, /status, /reload, /clear, /help
- [x] `webhook_server.py`: Flask on port 8443 with secret token verification
- [x] `setup_webhook.py`: one-time webhook registration script
- [x] Tailscale installed on home machine (macOS — GUI app + CLI alias)
- [x] Tailscale Funnel exposing port 8443 (`tailscale funnel --bg 8443`)
- [x] Telegram webhook URL configured to Tailscale Funnel URL
- [x] Tailscale installed on phone + travel laptop
- [x] Test: Telegram message → twin responds with memory-aware answer ✅
- [x] Test: works from phone over cellular (not home WiFi) ✅
- [x] **Done:** Full round-trip from phone: Telegram → twin agent → MCP tools → response back to Telegram

### Week 4 (Mar 29 – Apr 4) — Orchestration + Hardening | 4-6 hrs

Reprioritized into tiers after Week 3 completion (Mar 28).

**Tier 1 — Must have before travel:**
- [ ] Persistent webhook server (launchd plist on macOS — survives reboots and terminal closes)
- [ ] Persistent Tailscale Funnel (verify `--bg` survives reboot, or add to launchd)
- [ ] Qdrant + Ollama Docker containers: `restart: unless-stopped` confirmed
- [ ] Error handling: agent errors don't crash the server, reported to Telegram

**Tier 2 — High value for daily use abroad:**
- [ ] `cron_tasks.py`: morning briefing (summarize tasks, surface context, push to Telegram at 6 AM)
- [ ] Cron job installed and tested
- [ ] Logging to file (not just stdout — debuggable remotely via Tailscale SSH)
- [ ] Approval flow: wire Telegram inline buttons for APPROVAL_REQUIRED tools (promote GMAIL_SEND_EMAIL, GITHUB_CREATE_PULL_REQUEST from blocked to approval_required)

**Tier 3 — Nice to have, can wait until post-travel:**
- [ ] `cron_tasks.py`: weekly research digest
- [ ] `file_watcher.py`: watchdog on `/twin/inbox/`, triggers processing
- [ ] GitHub webhook receiver (`/github` endpoint with HMAC verification)
- [ ] Token usage tracking / cost dashboard

- [ ] **Done when:** Morning briefing fires automatically, webhook server survives reboot, errors don't crash the agent

### Week 5 (Apr 5-11) — Travel Prep + Stabilization | 3-5 hrs

- [ ] All Tier 1 items from Week 4 verified working after reboot
- [ ] Full workflow test from phone (not on home WiFi):
  - [ ] Morning briefing received via Telegram
  - [ ] Research query → web search → response
  - [ ] Code review request → GitHub PR read → analysis
  - [ ] Email draft → approval prompt → (simulated) send
- [ ] Friction log template seeded in `/twin/memories/meta/friction_log.md`
- [ ] Top up working memory with any missing context
- [ ] **Done when:** You're confident the twin will stay running while you're abroad and you can interact with it from any network

### Buffer (Apr 12-13)

- [ ] Fix issues found during Week 5 testing
- [ ] Depart with confidence

---

## 7. Quick Reference Card

### Models & Pricing

| Model | Rate (in/out per MTok) | Use For |
|-------|----------------------|---------|
| Haiku 4.5 | $1 / $5 | Routing, classification, simple extraction |
| Sonnet 4.5 | $3 / $15 | Daily workhorse — research, drafts, code review |
| Opus 4.6 | $5 / $25 | Architecture, strategy, complex debugging |

### Free Tier Limits

| Service | Limit | Projected Usage | Headroom |
|---------|-------|----------------|----------|
| Tavily | 1,000 credits/month | ~235 credits | 4x |
| Composio | 1,000 calls/hour (rate limit) | ~15 calls/hour peak | 70x |

### MCP Slots

| Slot | Server | Connection |
|------|--------|------------|
| 1 | Qdrant MCP | localhost:6333 |
| 2 | Filesystem MCP | /twin/ root |
| 3 | Tavily MCP | Remote URL or local npm |
| 4 | Composio Rube | Composio cloud + local SDK |
| 5 | Reserved | Earned by friction log |

### Key Ports

| Service | Port |
|---------|------|
| Qdrant REST | 6333 |
| Qdrant gRPC | 6334 |
| Ollama | 11434 |
| Telegram webhook | 8443 |

### Monthly Budget: $13-38

---

## 8. Memory Lifecycle Management

### How Memory Grows

Each invocation reads from and writes to two memory layers. At L1-L2 usage, the twin generates ~20-40 Qdrant chunks per day and updates working memory files a few times per day. Over weeks and months, three maintenance problems emerge. None require action during the build phase (Weeks 1-5), but the Qdrant schema and file structure already support them — implement when you feel the friction.

### 8.1 Problem: Stale Knowledge (Month 3+)

Research from March becomes less relevant by September. Without intervention, retrieval returns a mix of current and outdated context, and Claude can't tell which is authoritative.

**Solution: Confidence decay + filtered retrieval**

```python
# memory_maintenance.py — run weekly via cron

from datetime import datetime, timedelta
from qdrant_client.models import Filter, FieldCondition, Range

def decay_confidence(client, collection="twin_knowledge"):
    """Reduce confidence on old, unaccessed chunks.
    Chunks accessed recently via retrieval should have 
    their confidence refreshed (see retrieval wrapper below).
    """
    cutoff = (datetime.utcnow() - timedelta(days=90)).isoformat()
    
    # Find old chunks that haven't been updated recently
    old_chunks = client.scroll(
        collection_name=collection,
        scroll_filter=Filter(
            must=[
                FieldCondition(
                    key="updated_at",
                    range=Range(lt=cutoff)
                ),
                FieldCondition(
                    key="confidence",
                    range=Range(gte=0.3)  # Don't decay what's already low
                ),
            ]
        ),
        limit=100,
    )
    
    for point in old_chunks[0]:
        new_confidence = max(0.1, point.payload["confidence"] - 0.15)
        client.set_payload(
            collection_name=collection,
            points=[point.id],
            payload={"confidence": new_confidence},
        )


def search_with_freshness(client, query_vector, min_confidence=0.3, limit=10):
    """Retrieve from Qdrant, filtering out low-confidence chunks
    and boosting recently validated knowledge."""
    results = client.search(
        collection_name="twin_knowledge",
        query_vector=query_vector,
        query_filter=Filter(
            must=[
                FieldCondition(
                    key="confidence",
                    range=Range(gte=min_confidence)
                )
            ]
        ),
        limit=limit,
    )
    
    # Refresh confidence on chunks that were useful enough to retrieve
    for result in results:
        if result.score > 0.75:  # Highly relevant retrieval
            client.set_payload(
                collection_name="twin_knowledge",
                points=[result.id],
                payload={
                    "confidence": min(1.0, result.payload["confidence"] + 0.1),
                    "updated_at": datetime.utcnow().isoformat(),
                },
            )
    
    return results
```

**Effect:** Knowledge that keeps getting retrieved stays fresh. Knowledge that's never accessed decays toward a floor of 0.1 (still retrievable with explicit low-confidence queries, but filtered out of normal retrieval). This is a natural attention mechanism — the twin's memory self-curates based on what's actually useful.

**Cron schedule:** Weekly, after the backup job. `0 3 * * 0 python memory_maintenance.py decay`

### 8.2 Problem: Duplicate Chunks (Month 1-2)

When the twin researches the same topic twice, it creates overlapping chunks. Over time, retrieval returns 6 variations of "Tavily free tier is 1,000 credits" instead of 10 diverse results.

**Solution: Deduplication at write time**

```python
# memory_writer.py — smart upsert with deduplication

from qdrant_client.models import PointStruct
import uuid

def smart_upsert(client, content: str, metadata: dict, 
                 collection="twin_knowledge", threshold=0.92):
    """Upsert a chunk, merging with near-duplicates if they exist.
    
    If a semantically similar chunk exists (cosine > threshold):
      → Update that chunk's content, metadata, and confidence
    Otherwise:
      → Insert as new chunk
    
    Returns: (point_id, "updated" | "inserted")
    """
    vector = embed(content)
    
    # Check for near-duplicates
    similar = client.search(
        collection_name=collection,
        query_vector=vector,
        limit=1,
        score_threshold=threshold,
    )
    
    if similar:
        # Near-duplicate found — refresh rather than duplicate
        existing = similar[0]
        client.set_payload(
            collection_name=collection,
            points=[existing.id],
            payload={
                "content": content,
                "updated_at": datetime.utcnow().isoformat(),
                "confidence": 1.0,
                **metadata,
            },
        )
        # Also update the vector in case wording shifted
        client.update_vectors(
            collection_name=collection,
            points=[PointStruct(
                id=existing.id,
                vector=vector,
                payload=existing.payload,
            )],
        )
        return existing.id, "updated"
    else:
        # Genuinely new knowledge
        point_id = str(uuid.uuid4())
        client.upsert(
            collection_name=collection,
            points=[PointStruct(
                id=point_id,
                vector=vector,
                payload={
                    "content": content,
                    "created_at": datetime.utcnow().isoformat(),
                    "updated_at": datetime.utcnow().isoformat(),
                    "confidence": 1.0,
                    **metadata,
                },
            )],
        )
        return point_id, "inserted"
```

**When to implement:** Before the June checkpoint. By month 2 you'll have enough accumulated chunks that retrieval quality noticeably improves with deduplication. Use `smart_upsert` everywhere the twin writes to Qdrant — it replaces direct `client.upsert()` calls.

### 8.3 Problem: Working Memory Bloat (Month 4+)

Files like `decisions_log.md` and `task_queue.md` grow with every update. Eventually the twin loads 50K+ tokens of working memory at invocation start, burning input costs and diluting Claude's attention.

**Solution: Archival rotation — summarize old content into Qdrant, keep working files lean**

```python
# memory_archiver.py — rotate working memory files

MAX_WORKING_MEMORY_TOKENS = 3000  # Per file, approximate

def archive_if_needed(filepath: str, client, collection="twin_knowledge"):
    """Check if a working memory file exceeds the threshold.
    If so, summarize the older content, store in Qdrant,
    and trim the file to recent entries only.
    """
    content = Path(filepath).read_text()
    token_estimate = len(content.split()) * 1.3  # Rough approximation
    
    if token_estimate < MAX_WORKING_MEMORY_TOKENS:
        return  # File is fine
    
    # Split content: keep recent 20%, archive older 80%
    lines = content.split("\n")
    split_point = len(lines) // 5  # Keep bottom 20% (most recent)
    
    to_archive = "\n".join(lines[:len(lines) - split_point])
    to_keep = "\n".join(lines[len(lines) - split_point:])
    
    # Summarize the archived portion (use Haiku — it's cheap)
    summary = call_claude(
        model="claude-haiku-4-5-20251001",
        messages=[{
            "role": "user",
            "content": f"Summarize the key decisions and facts from "
                       f"this log. Preserve specific names, dates, and "
                       f"rationale. Be concise.\n\n{to_archive}"
        }],
    )
    
    # Store summary in Qdrant as deep memory
    filename = Path(filepath).name
    smart_upsert(client, summary, {
        "source": "working_memory_archive",
        "domain": "general",
        "tags": [f"archived_from:{filename}"],
    })
    
    # Also store the full original text as a separate chunk
    # (retrievable if the summary loses important detail)
    smart_upsert(client, to_archive, {
        "source": "working_memory_archive_full",
        "domain": "general",
        "tags": [f"archived_from:{filename}", "full_text"],
        "confidence": 0.7,  # Lower priority than summary
    })
    
    # Trim the working file
    Path(filepath).write_text(to_keep)


def rotate_all_working_memory(client):
    """Check all working memory files. Run monthly."""
    memory_dir = Path("/twin/memories/")
    for filepath in memory_dir.rglob("*.md"):
        archive_if_needed(str(filepath), client)
```

**Effect:** Working memory stays lean and focused on recent context. Older decisions, logs, and task history migrate into Qdrant where they're retrievable by semantic search but don't consume input tokens on every invocation. The twin's "attention span" stays sharp as its knowledge base grows.

**Cron schedule:** Monthly. `0 4 1 * * python memory_archiver.py`

### Implementation Timeline

| When | What | Why |
|------|------|-----|
| **Weeks 1-5** | Nothing — just read and write | Corpus is small, everything is fresh |
| **Month 1-2** | `smart_upsert` deduplication | Retrieval starts returning redundant chunks |
| **Month 3** | Confidence decay + filtered retrieval | Old research mixed with current context |
| **Month 4+** | Working memory archival rotation | File sizes approaching token budget |

### Design Principle

The two-layer memory architecture handles this naturally. Working memory is the **attention layer** — small, current, always loaded. Deep memory is the **knowledge layer** — large, searchable, loaded on demand. Memory lifecycle management is just the process of migrating information from attention to knowledge as it ages, while keeping both layers clean.

---

## 9. Key Dates

| Date | Milestone | Status |
|------|-----------|--------|
| **Mar 9** | Week 1 complete — core agent + memory working | ✅ Complete |
| **Mar 16** | Week 2 complete — all MCP slots operational | ✅ Complete |
| **Mar 28** | Week 3 complete — Telegram + remote access working | ✅ Complete (5 days late) |
| **Apr 4** | Week 4 complete — orchestration + guardrails | 🔲 In progress |
| **Apr 11** | Week 5 complete — travel-ready, stabilized | 🔲 |
| **Apr 13** | Buffer ends — depart | 🔲 |
| **Jun 1** | Phase 1b reassessment checkpoint | 🔲 |

---

## 10. Security Implementation Checklist

### 10.1 Network Security — What's Exposed, What's Not

```
PUBLIC INTERNET (via Tailscale Funnel)
  └── :443 → proxied to localhost:8443 (webhook receiver ONLY)
       ├── /github    — GitHub webhook endpoint
       ├── /telegram  — Telegram webhook endpoint
       └── /health    — Uptime check
       Everything else → 404

TAILSCALE MESH (your devices only)
  └── All ports accessible: SSH, Qdrant, Ollama, agent, logs

LOCAL MACHINE ONLY (127.0.0.1 binding)
  ├── :6333  — Qdrant REST
  ├── :6334  — Qdrant gRPC
  ├── :11434 — Ollama API
  └── :8443  — Webhook receiver (also Funneled)

NOT ACCESSIBLE from internet, LAN, or anywhere except localhost:
  Qdrant, Ollama, SSH (unless via Tailscale mesh)
```

### 10.2 Docker: Bind Services to Localhost

**Critical.** Default Docker port mapping (`6333:6333`) binds to `0.0.0.0` — all network interfaces, meaning anyone on your home WiFi could reach Qdrant. Always bind to `127.0.0.1`:

```yaml
# docker-compose.yml — SECURE port binding
services:
  qdrant:
    image: qdrant/qdrant:latest
    ports:
      - "127.0.0.1:6333:6333"    # Localhost only
      - "127.0.0.1:6334:6334"    # Localhost only
    volumes:
      - ./qdrant_data:/qdrant/storage
    restart: unless-stopped

  ollama:
    image: ollama/ollama:latest
    ports:
      - "127.0.0.1:11434:11434"  # Localhost only
    volumes:
      - ./ollama_data:/root/.ollama
    restart: unless-stopped
```

This replaces the simpler compose file in Section 2.4. Use this version.

### 10.3 Webhook Signature Verification (Non-Negotiable)

**GitHub** — HMAC-SHA256 with shared secret:

```python
import hmac, hashlib

def verify_github_signature(payload_body: bytes, signature_header: str, secret: str) -> bool:
    if not signature_header:
        return False
    expected = "sha256=" + hmac.new(
        secret.encode(), payload_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header)

# In your webhook handler:
# signature = request.headers.get("X-Hub-Signature-256")
# if not verify_github_signature(request.data, signature, GITHUB_WEBHOOK_SECRET):
#     return "Unauthorized", 401
```

**Telegram** — Secret token header:

```python
def verify_telegram(request, secret_token: str) -> bool:
    return request.headers.get("X-Telegram-Bot-Api-Secret-Token") == secret_token

# Set the secret when registering webhook:
# curl -X POST "https://api.telegram.org/bot<TOKEN>/setWebhook" \
#   -d "url=https://your-machine.ts.net/telegram" \
#   -d "secret_token=YOUR_RANDOM_SECRET"
```

### 10.4 Webhook Receiver Hardening

```python
# webhook_server.py — security essentials

from flask import Flask, request, abort
import time
from collections import defaultdict

app = Flask(__name__)

# --- Rate limiting (simple in-memory) ---
request_counts = defaultdict(list)
RATE_LIMIT = 60  # max requests per minute per IP

def rate_limit_check(ip: str) -> bool:
    now = time.time()
    request_counts[ip] = [t for t in request_counts[ip] if now - t < 60]
    if len(request_counts[ip]) >= RATE_LIMIT:
        return False
    request_counts[ip].append(now)
    return True

@app.before_request
def security_checks():
    if not rate_limit_check(request.remote_addr):
        abort(429)  # Too Many Requests

# --- Only defined routes respond ---
@app.route("/github", methods=["POST"])
def github_webhook():
    # Verify signature first, reject if invalid
    ...

@app.route("/telegram", methods=["POST"])
def telegram_webhook():
    # Verify secret token first, reject if invalid
    ...

@app.route("/health", methods=["GET"])
def health():
    return "ok", 200

# Everything else → 404 automatically (Flask default)
```

### 10.5 Telegram User ID Allowlisting

Even with valid webhook signatures, only process messages from your Telegram account:

```python
ALLOWED_USER = int(os.getenv("TELEGRAM_ALLOWED_USER_ID"))

async def handle_message(update):
    if update.effective_user.id != ALLOWED_USER:
        return  # Silent reject — don't even acknowledge
    # ... process message
```

### 10.6 Tailscale Account Security

- [ ] Enable two-factor authentication on Tailscale account
- [ ] Use a strong, unique password (not reused)
- [ ] Review device list periodically — remove devices you don't recognize
- [ ] Consider Tailscale ACLs to restrict which devices can reach which ports (advanced, optional for Phase 1a)

### 10.7 Secrets Management

- [ ] All API keys and tokens in `.env` file, NEVER in code
- [ ] `.env` in `.gitignore` — confirm before first commit
- [ ] Generate `GITHUB_WEBHOOK_SECRET`: `openssl rand -hex 32`
- [ ] Generate Telegram `secret_token`: `openssl rand -hex 32`
- [ ] File permissions: `chmod 600 .env`

### 10.8 Data Backup (Deep Memory Protection)

Qdrant data and working memory are the twin's brain — losing them means starting over.

```bash
# Weekly backup cron (Sundays 2 AM)
0 2 * * 0 tar -czf ~/backups/qdrant_$(date +\%Y\%m\%d).tar.gz /twin/qdrant_data/
0 2 * * 0 tar -czf ~/backups/memories_$(date +\%Y\%m\%d).tar.gz /twin/memories/

# Retain last 4 backups, delete older
0 3 * * 0 find ~/backups/ -name "*.tar.gz" -mtime +28 -delete
```

Optional: sync `~/backups/` to cloud storage (encrypted) for offsite protection.

### 10.9 Security Checklist — Build Phase

**Week 1:** ✅
- [x] `.env` file created with proper permissions (600)
- [x] `.gitignore` includes `.env`, `qdrant_data/`, `ollama_data/`
- [x] Docker ports bound to `127.0.0.1` (not `0.0.0.0`)

**Week 2:** ✅
- [x] Qdrant not accessible from LAN (test from another device on WiFi)

**Week 3:** ✅
- [ ] GitHub webhook secret generated and configured (deferred — GitHub webhook endpoint not yet active)
- [x] Telegram secret token generated and configured (via `setup_webhook.py`)
- [x] Webhook signature verification implemented and tested (`X-Telegram-Bot-Api-Secret-Token`)
- [x] Telegram user ID allowlisting confirmed (pending test from different account — not a blocker)
- [ ] Rate limiting active on webhook receiver (in code but not load-tested)
- [x] Tailscale 2FA enabled (via GitHub SSO with 2FA)
- [x] Funnel active on port 8443 only

**Week 4:**
- [ ] Trust taxonomy enforced in dispatcher (APPROVAL_REQUIRED tools → Telegram prompt)
- [ ] Logging: all webhook requests logged with source IP, path, signature pass/fail
- [ ] No sensitive data in Telegram message text (use references, not raw secrets)

**Week 5:**
- [ ] Backup cron installed and tested (manual trigger, verify restore)
- [ ] Full security walkthrough: attempt to reach Qdrant from phone without Tailscale → should fail
- [ ] Verify launchd services restart cleanly after simulated failure

---

## 11. Reference: Docker Operations Cheat Sheet

### Startup & Shutdown

```bash
# Start all services (Qdrant + Ollama) in background
docker compose up -d

# Stop all services (data preserved in volumes)
docker compose down

# Restart a single service
docker compose restart qdrant

# View running containers
docker compose ps
```

### Logs & Debugging

```bash
# View logs for a service (live follow)
docker compose logs -f qdrant
docker compose logs -f ollama

# View last 50 lines only
docker compose logs --tail=50 qdrant

# Get a shell inside a container (for debugging)
docker exec -it qdrant /bin/bash
docker exec -it ollama /bin/bash
```

### Ollama Model Management

```bash
# Pull the embedding model (first-time setup)
docker exec ollama ollama pull nomic-embed-text

# List installed models
docker exec ollama ollama list

# Test embedding generation
curl http://localhost:11434/api/embeddings \
  -d '{"model": "nomic-embed-text", "prompt": "test"}'
```

### Qdrant Health & Status

```bash
# Health check
curl http://localhost:6333/healthz

# List collections
curl http://localhost:6333/collections

# Collection info (point count, etc.)
curl http://localhost:6333/collections/twin_knowledge
```

### Updates & Maintenance

```bash
# Pull latest images
docker compose pull

# Recreate containers with new images (data preserved)
docker compose up -d

# Rollback: edit docker-compose.yml to pin previous image tag, then:
docker compose up -d

# Clean up unused images, stopped containers, build cache
docker system prune

# Check disk usage by Docker
docker system df
```

### Backup (Weekly Cron Recommended)

```bash
# Backup Qdrant data
tar -czf ~/backups/qdrant_$(date +%Y%m%d).tar.gz ./qdrant_data/

# Backup working memory
tar -czf ~/backups/memories_$(date +%Y%m%d).tar.gz /twin/memories/

# Automate via cron (Sundays at 2 AM):
# 0 2 * * 0 tar -czf ~/backups/qdrant_$(date +\%Y\%m\%d).tar.gz /twin/qdrant_data/
```

### Troubleshooting

```bash
# Container won't start? Check for port conflicts
sudo lsof -i :6333
sudo lsof -i :11434

# Out of disk space? Check Docker usage
docker system df
docker system prune -a   # Nuclear option: removes ALL unused images

# Qdrant or Ollama unreachable from Python?
# Verify they're running and ports are mapped:
docker compose ps
curl http://localhost:6333/healthz
curl http://localhost:11434/api/tags

# Container restarting in a loop? Check logs:
docker compose logs --tail=100 qdrant
```

### Key Principle

Only Qdrant and Ollama run in Docker. The Python twin agent runs directly on the host for fast edit-run cycles during development. Containerize the agent later (Week 5) for production hardening if desired.

---

## 12. Reference: Tailscale & Networking Guide

### Two Distinct Capabilities

**Tailscale (mesh VPN)** — Private encrypted network between YOUR devices only.

**Tailscale Funnel** — Exposes ONE specific port to the public internet for external services.

```
┌──────────────────────────────────────────────────┐
│  TAILSCALE MESH (private, encrypted, your devices)│
│                                                    │
│  Phone ←───────→ Home Machine ←───────→ Laptop    │
│  (Tokyo)         (Denver)              (anywhere)  │
│                                                    │
│  All ports accessible between your devices.        │
│  Invisible to the rest of the internet.            │
└──────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────┐
│  TAILSCALE FUNNEL (public, one port only)          │
│                                                    │
│  Telegram API ──→ :8443/telegram ──→ Home Machine │
│  GitHub       ──→ :8443/github   ──→ Home Machine │
│                                                    │
│  ONLY port 8443 is exposed. Everything else        │
│  (Qdrant :6333, Ollama :11434, SSH :22)           │
│  remains invisible to the public internet.         │
└──────────────────────────────────────────────────┘
```

### When to Use Which

| Scenario | Use | Why |
|----------|-----|-----|
| SSH into server from hotel | **Tailscale mesh** | Private, direct, encrypted E2E |
| Check Docker logs remotely | **Tailscale mesh** | Private admin access |
| Receive Telegram messages | **Tailscale Funnel** | Telegram servers need a public URL |
| Receive GitHub webhook POSTs | **Tailscale Funnel** | GitHub needs a public URL |
| Access Qdrant from phone | **Tailscale mesh** | Private, no reason to expose publicly |

### Setup Commands

**macOS (home machine):**
```bash
# Tailscale installs as GUI app — CLI needs alias
echo 'alias tailscale="/Applications/Tailscale.app/Contents/MacOS/Tailscale"' >> ~/.zshrc
source ~/.zshrc

# Join your tailnet (or sign in via menu bar icon)
tailscale up

# Check your device's Tailscale IP and name
tailscale status

# No sudo needed on macOS
```

**Linux:**
```bash
# Install Tailscale
curl -fsSL https://tailscale.com/install.sh | sh

# Join your tailnet (opens browser for auth)
sudo tailscale up

# Check your device's Tailscale IP and name
tailscale status
```

### Funnel Setup

```bash
# Expose port 8443 to the public internet via Funnel
# macOS: use --bg for background mode (persists after terminal closes)
tailscale funnel --bg 8443

# Linux:
sudo tailscale funnel 8443

# This creates a stable public URL:
#   https://home-machine.your-tailnet.ts.net/
#   (NOTE: no port number in the URL — Funnel handles the mapping)
#
# Give this URL to:
#   - Telegram (Bot webhook URL)
#   - GitHub (repo webhook settings)

# Verify Funnel is active
tailscale funnel status

# Turn off Funnel (stops public access)
tailscale funnel off    # macOS
sudo tailscale funnel off  # Linux
```

### Telegram Webhook Registration

```bash
# Tell Telegram where to send messages for your bot
curl -X POST "https://api.telegram.org/bot<YOUR_TOKEN>/setWebhook" \
  -d "url=https://home-machine.your-tailnet.ts.net/telegram"

# Verify it's set
curl "https://api.telegram.org/bot<YOUR_TOKEN>/getWebhookInfo"
```

### GitHub Webhook Registration

1. Go to your repo → Settings → Webhooks → Add webhook
2. Payload URL: `https://home-machine.your-tailnet.ts.net/github`
3. Content type: `application/json`
4. Secret: generate one, store in `.env` as `GITHUB_WEBHOOK_SECRET`
5. Events: select "Pull requests", "Issues", "Pushes" (or "Send me everything" to start)

### Security Notes

- **Mesh traffic** is end-to-end encrypted (WireGuard). Tailscale cannot read it.
- **Funnel traffic** is HTTPS-terminated at Tailscale's relay. Payloads are visible to Tailscale in transit. Fine for webhook payloads (not secrets).
- **Webhook signature verification**: Both GitHub (`X-Hub-Signature-256` header) and Telegram (`secret_token` parameter) support verifying that POSTs actually came from them. Implement this to prevent spoofed requests hitting your endpoint.
- **Only Funnel what you need.** Port 8443 only. Never funnel Qdrant, Ollama, or SSH.

### Troubleshooting

```bash
# Can't reach machine from phone?
tailscale status          # Both devices should show as connected
tailscale ping home-machine  # Direct connectivity test

# Funnel URL not responding?
tailscale funnel status   # Is Funnel active?
curl http://localhost:8443/health  # Is the local service running?

# Webhook not arriving?
# Check Telegram: getWebhookInfo shows pending_update_count
# Check GitHub: repo Settings → Webhooks → Recent Deliveries
# Check local logs: docker compose logs -f OR agent logs
```