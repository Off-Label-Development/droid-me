# droid-me — Personal Digital Twin

A personal AI assistant that captures the owner's knowledge, values, and decision-making patterns. Runs on a home server, talks via Telegram, costs $13-38/month.

**Phase:** 1a Alpha (Capable Draft Partner)  
**Target:** L2 Fidelity, L1-L2 Autonomy, 3-5 hrs/wk cognitive offload

---

## Architecture

```
Twin Agent (Python) ──→ Claude API (Haiku / Sonnet / Opus)
       │
       ├── Working Memory (/twin/memories/)  — loaded every invocation
       ├── Deep Memory (Qdrant)              — semantic search via MCP
       ├── Embeddings (Ollama)               — nomic-embed-text, 768 dims
       └── MCP Tools
            ├── Qdrant MCP      — deep memory retrieval
            ├── Filesystem MCP  — read/write files
            ├── Tavily MCP      — web search
            └── Composio MCP    — GitHub, Gmail, Drive
```

**No frameworks.** Pure Python + Anthropic SDK + a while loop. Designed with clean seams for LangGraph migration at Phase 2 if needed.

---

## Prerequisites

- Python 3.12+
- Docker & Docker Compose
- An Anthropic API key

---

## Setup

```bash
# Clone
git clone https://github.com/Off-Label-Development/droid-me.git
cd droid-me

# Environment
cp .env.example .env
# Edit .env → add your ANTHROPIC_API_KEY

# Docker services (Qdrant + Ollama)
# NOTE: Stop native Ollama first if installed (port 11434 conflict)
docker compose up -d

# Pull embedding model
docker exec ollama ollama pull nomic-embed-text

# Verify services
curl http://localhost:6333/healthz      # Qdrant → `healthz check passed%`
curl http://localhost:11434/api/tags    # Ollama → `{"models":[{"name":"nomic-embed-text:latest", ...`

# Create Qdrant collection (one-time)
python3 -c "
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
client = QdrantClient(host='localhost', port=6333)
client.create_collection(
    collection_name='twin_knowledge',
    vectors_config=VectorParams(size=768, distance=Distance.COSINE),
)
print('Collection created.')
"

# Confirm collection presence
curl http://localhost:6333/collections  # Qdrant → {"result":{"collections": [{"name":"twin_knowledge" ...

# Python environment
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run
python -m twin.agent.main
```

## CLI Commands

| Command | Effect |
|---------|--------|
| `quit` / `exit` | End session |
| `clear` | Reset conversation history (keeps memory) |
| `reload` | Refresh working memory from disk without restarting |

---

## Project Structure

```
droid-me/
├── CLAUDE.md                  # Context for Claude Code sessions
├── README.md                  # This file
├── docker-compose.yml         # Qdrant + Ollama (ports bound to localhost)
├── requirements.txt           # Python dependencies
├── .env.example               # Template — copy to .env, add keys
├── docs/                      # Research & planning documents
│
└── twin/
    ├── agent/
    │   ├── main.py            # Entry point — CLI conversation loop
    │   ├── dispatcher.py      # Model routing (Haiku/Sonnet/Opus)
    │   ├── memory_loader.py   # Loads working memory into context
    │   ├── system_prompt.py   # Assembles identity + memory prompt
    │   └── tool_registry.py   # Trust taxonomy for MCP tools
    ├── config/
    │   └── settings.py        # Centralized config, loads .env
    ├── memories/              # Working memory (loaded each invocation)
    │   ├── identity/          # Profile, communication style, ventures
    │   ├── active/            # Current projects, decisions, task queue
    │   ├── knowledge/         # Tech prefs, frameworks, domain context
    │   └── meta/              # Feedback log, friction log, patterns
    ├── triggers/              # Week 4: cron, file watcher, webhooks
    ├── interfaces/            # Week 3: Telegram bot
    ├── outputs/               # Twin-generated deliverables
    ├── inbox/                 # File watcher drop zone
    └── scratch/               # Temporary workspace
```

---

## Memory Architecture

**Two layers, complementary retrieval patterns:**

| Layer | System | How It Works |
|-------|--------|-------------|
| **Working Memory** | Markdown files in `/twin/memories/` | Loaded in full at every invocation. Active state, preferences, current context. |
| **Deep Memory** | Qdrant vector DB | Searched semantically on demand. Historical knowledge, past decisions, research. |

Working memory is the attention layer — small, current, always present.  
Deep memory is the knowledge layer — large, searchable, loaded when relevant.

---

## Model Routing

| Task | Model | Cost (per 1M tokens in/out) |
|------|-------|-----------------------------|
| Classification, routing, simple extraction | Haiku 4.5 | $1 / $5 |
| Default workhorse | Sonnet 4.5 | $3 / $15 |
| Architecture, strategy, deep reasoning | Opus 4.6 | $5 / $25 |
| Batch jobs (digests, indexing) | Sonnet via Batch API | 50% off |

---

## Trust Taxonomy

Every MCP tool is classified before execution:

| Level | Behavior | Examples |
|-------|----------|---------|
| **autonomous** | Execute immediately | search, read, list |
| **draft_notify** | Execute + notify | write_file, upsert |
| **approval_required** | Ask first via Telegram | send, push, publish |
| **blocked** | Refuse | delete, merge, close |

Unknown tools default to `approval_required`. See `tool_registry.py` for the full classification engine.

---

## Docker Notes

- Container names pinned via `container_name` in `docker-compose.yml`
- All ports bound to `127.0.0.1` — not accessible from LAN
- Native Ollama must be stopped before Docker Ollama (port 11434 conflict)

---

## Build Timeline

| Week | Focus | Status |
|------|-------|--------|
| 1 (Mar 3-9) | Core agent + memory | ✅ In progress |
| 2 (Mar 10-16) | Qdrant + MCP tools | Upcoming |
| 3 (Mar 17-23) | Telegram + remote access | Upcoming |
| 4 (Mar 24-30) | Orchestration + guardrails | Upcoming |
| 5 (Mar 31-Apr 6) | Travel prep + stabilization | Upcoming |

Must be operational before international travel in April.

---

## Key Documents

Research and planning docs live in `docs/`:

| Document | Purpose |
|----------|---------|
| `build-bible.md` | Master build reference — architecture, specs, checklists |
| `session-3-autonomy-tooling-plan.md` | MCP strategy, orchestration, guardrails |
| `session-4-cost-viability-analysis.md` | Cost projections, model routing economics |
| `builder-profile.md` | Identity seed — who the user is, preferences, style |
| `capability-framework.md` | How to evaluate the twin's maturity |

---

## License

Private project. Not open source.