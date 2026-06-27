# droid-me — Personal Digital Twin

A personal AI assistant that captures Nicholas Dana's knowledge, values, and decision-making patterns. Runs on a home server, talks via Telegram, costs $13-38/month.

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
            └── Composio MCP    — GitHub, Gmail, Google Calendar, Google Drive
```

**No frameworks.** Pure Python + Anthropic SDK + a while loop. Designed with clean seams for LangGraph migration at Phase 2 if needed.

---

## Prerequisites

- Python 3.11+
- Docker & Docker Compose
- An Anthropic API key
- A Composio API key (platform.composio.dev)
- A Tavily API key (app.tavily.com)
- For Spike 3 evals: optional HuggingFace API key and Ollama token

---

## Setup

```bash
# Clone
git clone https://github.com/Off-Label-Development/droid-me.git
cd droid-me

# Environment
cp .env.example .env
# Edit .env → add your API keys (see .env.example for required vars)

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
curl http://localhost:6333/collections | python3 -m json.tool

# Python environment
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Seed deep memory (run once per document)
python tools/chunk_and_upsert.py docs/build-bible.md --source research --domain general
python tools/chunk_and_upsert.py docs/builder-profile.md --source identity --domain general
python tools/chunk_and_upsert.py docs/capability-framework.md --source research --domain general
python tools/chunk_and_upsert.py docs/session-4-cost-viability-analysis.md --source research --domain general

# Composio auth (one-time — authenticates GitHub, Gmail, Calendar, Drive)
python tools/composio_auth.py
# Save the printed MCP URL → COMPOSIO_MCP_URL in .env

# Run
python -m twin.agent.main
```

## Testing

The project ships with a full pytest suite covering unit, integration, and API layers. Coverage is enforced at **80%** minimum via CI.

### Install test dependencies

```bash
# From your activated venv (after pip install -r requirements.txt)
pip install -r requirements-test.txt
```

### Run the tests

```bash
# All tests with coverage (mirrors CI)
pytest

# Quick run — no coverage overhead
pytest --no-cov -q

# Single file or directory
pytest tests/unit/test_dispatcher.py -v
pytest tests/unit/ -v
pytest tests/integration/ -v
pytest tests/api/ -v
```

### Coverage reports

`pytest` (with no extra flags) writes:
- **Terminal summary** — missing lines printed inline  
- **HTML report** — open `htmlcov/index.html` in a browser for a line-level breakdown

```bash
open htmlcov/index.html     # macOS
xdg-open htmlcov/index.html  # Linux
```

### Test structure

```
tests/
├── conftest.py                         # Shared fixtures (tmp memory dir, Anthropic stubs)
├── unit/                               # Per-module, all external I/O mocked
│   ├── test_dispatcher.py              # ModelTier routing, ModelClient (mock Anthropic)
│   ├── test_memory_loader.py           # load_working_memory, format_memory_context
│   ├── test_tool_registry.py           # classify_tool, should_proceed, audit_tools
│   ├── test_tools_filesystem.py        # fs_read/write/list (patched roots)
│   ├── test_tools_qdrant.py            # qdrant_search/upsert (mock Qdrant + Ollama)
│   ├── test_tools_tavily.py            # tavily_search/extract (mock TavilyClient)
│   ├── test_tool_tracer.py             # traced_execute_tool, _sanitize_args
│   ├── test_session_stats.py           # accumulate, write_stats
│   ├── test_telegram_bot.py            # handle_update, message splitting, approvals
│   ├── test_setup_webhook.py           # setup_webhook.main()
│   └── test_utils.py                   # format_user_message
├── integration/                        # Multi-module flows, no external services
│   ├── test_system_prompt.py           # build_system_prompt end-to-end
│   ├── test_tool_execution.py          # execute_tool dispatch loop
│   ├── test_main_process_response.py   # tool-use cycles, trust gating
│   └── test_run_conversation.py        # CLI loop (quit, clear, reload, API error)
└── api/                                # Flask test client — no live server needed
    └── test_webhook_server.py          # /health, /telegram, /clear, /reload
```

### Key conventions

- **No real API calls** in any test. Anthropic, Qdrant, Ollama, Tavily, and Telegram are fully mocked via `unittest.mock`.
- **Filesystem tests patch the roots** — `WRITABLE_ROOTS`, `READABLE_ROOTS`, `TWIN_ROOT`, and `PROJECT_ROOT` on `twin.agent.tools_filesystem` are redirected to `tmp_path` so no real `/twin/` paths are touched.
- **Test naming:** `test_<function>_<scenario>_<expected_outcome>` (e.g. `test_fs_read_missing_file_returns_error_string`)
- **Async tests** use `@pytest.mark.asyncio` (configured globally via `asyncio_mode = auto` in `pytest.ini`)

### CI

Tests run automatically via GitHub Actions on every push to `main` and on every pull request. The workflow is defined in `.github/workflows/tests.yml`. A coverage HTML artifact is uploaded on every run (retained 14 days).

---

## Spike 3 provider eval

Spike 3 is gated behind the Stage 1 smoke test runbook at
`/home/runner/work/droid-me/droid-me/twin/outputs/runbooks/nanobot_local_install.md`.
Do **not** run the quality eval until that runbook is marked PASS.

The eval runner lives at `python -m twin.agent.eval_runner` and writes outputs to
`/home/runner/work/droid-me/droid-me/twin/outputs/research/nanobotspikeresults/`.

### Provider scope

- `SPIKE3_TEST_SCOPE=baseline` → Anthropic baseline only (`claude-sonnet-4-6`)
- `SPIKE3_TEST_SCOPE=candidates` → candidate providers only
- `SPIKE3_TEST_SCOPE=all` → baseline + all candidates (default)

`SPIKE3_PROVIDERS` can override the scope with an explicit provider-family list
such as `anthropic,hf,ollama`.

### Default candidate models

- **Anthropic baseline:** `claude-sonnet-4-6`
- **HuggingFace:** `nemotron-3-ultra`
- **Ollama:** `minimax-m3`, `gemma4:31b-cloud`, `nemotron-3-ultra:cloud`,
  `Qwen3.6:27b-cloud`, `kimi-k2.6:cloud`

### Example commands

```bash
# Baseline first
SPIKE3_TEST_SCOPE=baseline python -m twin.agent.eval_runner

# Candidate-only sweep after Stage 1 PASS
SPIKE3_TEST_SCOPE=candidates python -m twin.agent.eval_runner

# Full baseline + candidate comparison
SPIKE3_TEST_SCOPE=all python -m twin.agent.eval_runner
```

See `.env.example` for the required `HF_API_KEY`, `OLLAMA_API_KEY` / `OLLAMA_TOKEN`,
`HF_MODELS`, and `OLLAMA_MODELS` settings.

---

## CLI Commands

| Command | Effect |
|---------|--------|
| `quit` / `exit` | End session |
| `clear` | Reset conversation history (keeps memory) |
| `reload` | Refresh working memory from disk without restarting |
| `model <model-name.` | Restart conversation with new model ( opus / sonnet / haiku ) |

---

## Project Structure

```
droid-me/
├── CLAUDE.md                  # Context for Claude Code sessions
├── README.md                  # This file
├── CONTRIBUTING.md            # Test patterns and contribution guide
├── docker-compose.yml         # Qdrant + Ollama (ports bound to localhost)
├── requirements.txt           # Python dependencies
├── requirements-test.txt      # Test-only dependencies (pytest, pytest-cov, etc.)
├── pytest.ini                 # pytest config — coverage threshold, asyncio mode
├── .env.example               # Template — copy to .env, add keys
├── .github/
│   └── workflows/
│       └── tests.yml          # CI: runs pytest on every push/PR
├── docs/                      # Research & planning documents
├── tools/                     # Utility scripts (run directly, not via twin)
│   ├── chunk_and_upsert.py    # Chunk markdown docs + upsert to Qdrant
│   ├── composio_auth.py       # One-time Composio OAuth setup
│   └── composio_add_toolkit.py # Add a new Composio toolkit after initial setup
├── tests/                     # pytest test suite (82% coverage)
│   ├── conftest.py            # Shared fixtures
│   ├── unit/                  # Per-module unit tests
│   ├── integration/           # Multi-module integration tests
│   └── api/                   # Flask endpoint tests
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

**Chunking strategy:** Documents split by `##` headings, chunked at ~1500 chars with 10% (150 char) overlap between consecutive chunks. Embeddings via `nomic-embed-text` (768 dims, Ollama).

**Indexed documents:**

| Document | Source | Domain |
|----------|--------|--------|
| `build-bible.md` | research | general |
| `builder-profile.md` | identity | general |
| `capability-framework.md` | research | general |
| `session-4-cost-viability-analysis.md` | research | general |

To purge and re-index a document:
```bash
python tools/chunk_and_upsert.py docs/build-bible.md --purge --source research --domain general
```

---

## Composio Integration

Composio (Slot 4 MCP) provides managed OAuth for GitHub, Gmail, Google Calendar, and Google Drive.

**Package:** `composio` (v3 API). Note: `composio-core` is deprecated — do not use.

**Auth configs** are created in the Composio dashboard at `platform.composio.dev/auth-configs` before running `composio_auth.py`.

**Adding a new toolkit after initial setup:**
```bash
python tools/composio_add_toolkit.py
```
The script prints the session MCP URL for comparison against your saved `COMPOSIO_MCP_URL`. If they match, the existing URL picks up new toolkits automatically and `.env` doesn't need updating.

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
- Pretty-print curl output: pipe through `| python3 -m json.tool`

---

## Known Gotchas

- **Python version:** Must be 3.11+. `modelcontextprotocol>=1.0.0` requires 3.10+. Create venv explicitly: `python3.11 -m venv .venv`
- **Composio package:** Install `composio`, not `composio-core` (deprecated). Use `api_key=` as keyword argument: `Composio(api_key=...)`
- **Anthropic API key:** Tied to a specific workspace. If credits land but API still rejects, verify the key matches the workspace that received the credits.
- **Qdrant chunking:** Always use `tools/chunk_and_upsert.py` directly — do not ask the twin to chunk and upsert large documents (rate limits + token cost).
- **MCP output token limit:** When asking the twin to perform multi-step tasks, instruct it to report results one step at a time. Silent truncation at 4096 output tokens can cause apparent task completion with no actual work done.

---

## Build Timeline

| Week | Focus | Status |
|------|-------|--------|
| 1 (Mar 3-9) | Core agent + memory | ✅ Complete |
| 2 (Mar 10-16) | Qdrant + MCP tools | ✅ Complete |
| 3 (Mar 17-23) | Telegram + remote access | 🔄 In progress |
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
| `builder-profile.md` | Identity seed — who Nich is, preferences, style |
| `capability-framework.md` | How to evaluate the twin's maturity |

---
## Asyncio Crash Course (2026-03-23)

The core mental model: async lets your code wait for slow things (HTTP calls, DB queries) without blocking other work. In your twin, that's mainly Telegram API calls and Claude API calls happening while the webhook server stays responsive.

**The three things that will bite you this week:**

**1. You can't mix sync and async carelessly.** Your `main.py` agent loop is fully synchronous — `anthropic.Anthropic()` makes blocking HTTP calls. The Telegram bot needs async because it's firing off multiple HTTP requests (typing indicator, then the actual response, maybe a notification). That's why `webhook_server.py` runs an async event loop in a background thread and uses `asyncio.run_coroutine_threadsafe()` to bridge the two worlds. Don't try to `await` anything inside Flask route handlers directly — Flask is sync by default.

**2. `await` only works inside `async def`.** If you see `RuntimeWarning: coroutine was never awaited`, you called an async function without `await`. This is the most common mistake:

```python
# Wrong — creates a coroutine object, never executes it
send_message(chat_id, "hello")

# Right
await send_message(chat_id, "hello")
```

If you're in a sync context and need to call an async function, use:
```python
asyncio.run_coroutine_threadsafe(some_async_fn(), loop).result(timeout=30)
```

**3. `httpx.AsyncClient` must be used within async context.** That's why `telegram_bot.py` creates a new `async with httpx.AsyncClient()` per call. This is fine for your volume (you're the only user). Don't create a module-level async client — it gets messy with event loop lifecycle.

**What you don't need to worry about yet:**

- **Concurrency bugs** — you're the only user, so there's effectively one request in flight at a time. No race conditions to think about.
- **`asyncio.gather()`** — useful for parallel calls, but you don't need it. Your flow is sequential: receive message → call agent → send response.
- **Async database drivers** — Qdrant's Python client is sync, and that's fine. Don't go replacing it.
- **ASGI / async Flask alternatives** — Switching to FastAPI or Quart would let you `await` directly in route handlers, which is cleaner. But it's a refactor with no payoff at your current scale. Flag it for later if the thread-bridging pattern starts feeling painful.

**The one rule of thumb:** if you're inside an `async def`, use `await` for any I/O. If you're inside a regular `def`, don't try to call async functions — go through the bridge. Keep those two worlds separate and you'll be fine.

---

## License

Private project. Not open source.