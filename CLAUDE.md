# CLAUDE.md — Digital Twin Project Context

## What This Is

A personal AI assistant ("digital twin") for Nicholas Dana. Python-based agent using Claude API + MCP tools, running on a home server with Telegram as the primary interface. Phase 1a alpha — simple, no frameworks, production-shaped code.

## Architecture (Non-Negotiable)

- **Agent core:** Pure Python + Anthropic SDK. No LangGraph/LangChain/CrewAI. The agent loop is ~50 lines.
- **Memory:** Two layers:
  - **Working memory:** Markdown files in `/twin/memories/` — loaded at invocation start
  - **Deep memory:** Qdrant vector DB (Docker, port 6333) — semantic search via MCP
- **Embeddings:** `nomic-embed-text` via Ollama (Docker, port 11434) — self-hosted, free
- **MCP tools (4 active, 1 reserved):**
  1. Qdrant MCP — deep memory retrieval
  2. Filesystem MCP — read/write files
  3. Tavily MCP — web search + content extraction
  4. Composio Rube MCP — GitHub, Gmail, Google Drive
  5. Reserved (earned by friction log)
- **Model routing:** Haiku (classify/route) → Sonnet (workhorse) → Opus (deep reasoning)
- **Interface:** Telegram bot (webhook mode, not polling)
- **Remote access:** Tailscale mesh + Funnel for webhooks
- **Triggers:** cron, watchdog file watcher, Flask/FastAPI webhooks, Telegram

## Code Conventions

- Python 3.11+
- Type hints on all function signatures
- Docstrings on all public functions
- No framework dependencies — plain functions with typed inputs/outputs
- Tools are generic callables: `async def execute_tool(name: str, args: dict) -> str`
- Model calls behind abstraction (dispatcher.py)
- All state is external (files or Qdrant) — never in Python globals or class attributes
- Agent loop lives in ONE function, not spread across files
- Memory loading is a distinct step before the agent loop
- Secrets in `.env`, never in code. `.env` is in `.gitignore`.
- Docker ports bound to `127.0.0.1` (not `0.0.0.0`)

## Framework Migration Seams (Keep Clean)

This codebase is designed so LangGraph can replace the agent loop later without rewriting tools or memory:
1. State is external (files + Qdrant)
2. Tool interface is generic (not Anthropic-specific)
3. Model calls are behind ModelClient abstraction
4. Agent loop is one replaceable function
5. Memory loading is a distinct pre-loop step

## Directory Structure

```
droid-me/
├── CLAUDE.md                  # This file
├── docs/                      # Research & planning documents
├── twin/
│   ├── agent/
│   │   ├── main.py            # Entry point, conversation loop
│   │   ├── dispatcher.py      # Model routing logic
│   │   ├── memory_loader.py   # Load working memory + query Qdrant
│   │   ├── tool_registry.py   # MCP tool permission sets
│   │   └── system_prompt.py   # Builds the full system prompt
│   ├── triggers/
│   │   ├── cron_tasks.py      # Morning briefing, weekly digest
│   │   ├── file_watcher.py    # watchdog on /twin/inbox/
│   │   └── webhook_server.py  # Flask app for GitHub events
│   ├── interfaces/
│   │   └── telegram_bot.py    # Telegram webhook adapter
│   ├── config/
│   │   ├── .env.example       # Template (never commit .env)
│   │   └── settings.py        # Model names, paths, limits
│   ├── memories/              # Working memory (loaded each invocation)
│   │   ├── identity/
│   │   ├── active/
│   │   ├── knowledge/
│   │   └── meta/
│   ├── outputs/               # Twin-generated deliverables
│   ├── inbox/                 # File watcher drop zone
│   └── scratch/               # Temporary workspace
├── docker-compose.yml         # Qdrant + Ollama
├── requirements.txt
├── .env.example               # Root-level copy for visibility
└── .gitignore
```

## Model Routing Rules

| Task Type | Model | Why |
|-----------|-------|-----|
| classify, route, extract_simple, summarize_short | Haiku 4.5 | Cheapest, fast |
| Default / everything else | Sonnet 4.5 | Workhorse |
| architecture, strategy, debug_complex, analysis_deep | Opus 4.6 | Deep reasoning |
| Batch jobs (digests, indexing) | Sonnet via Batch API | 50% discount |

## Trust Taxonomy for Tools

| Level | Behavior | Examples |
|-------|----------|---------|
| autonomous | Execute immediately | search, read, list, get |
| draft_notify | Execute + notify Nich | write_file, upsert, create_branch |
| approval_required | Ask Nich via Telegram first | send, push, post, comment |
| blocked | Refuse | delete, merge, close, remove |

Unknown tools default to `approval_required`.

## Docker Notes
- Container names are pinned via `container_name` in docker-compose.yml
- Use `docker compose exec <service>` for commands, not `docker exec <name>`
- Native Ollama must be stopped before starting Docker Ollama (port 11434 conflict)

## Key Constraints

- Must be travel-ready by April 6 (Telegram + Tailscale from abroad)
- Budget: $13-38/month (Claude API dominates)
- All infrastructure self-hosted on home machine
- Employer-associated account was used for research only — this build is personal
- Security: webhook signature verification is non-negotiable

## Owner

Nicholas Dana — Architect-Builder. Direct, concise communication. Prefers code examples over abstractions. Lead with the answer. Push back when headed in a suboptimal direction.
