"""Central configuration for the twin agent.

All paths, model identifiers, and operational limits live here.
Secrets live in .env (loaded via python-dotenv), not here.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root or twin/config/
_project_root = Path(__file__).resolve().parent.parent.parent
_env_paths = [_project_root / ".env", Path(__file__).parent / ".env"]
for p in _env_paths:
    if p.exists():
        load_dotenv(p)
        break

# ── Model identifiers ──────────────────────────────────────────
MODEL_HAIKU = "claude-haiku-4-5-20251001"
MODEL_SONNET = "claude-sonnet-4-5-20250929"
MODEL_OPUS = "claude-opus-4-6"

DEFAULT_MODEL = MODEL_SONNET
MAX_TOKENS_DEFAULT = 18000

# ── Paths ───────────────────────────────────────────────────────
PROJECT_ROOT = Path(_project_root)
TWIN_ROOT = PROJECT_ROOT / "twin"
MEMORIES_DIR = TWIN_ROOT / "memories"
OUTPUTS_DIR = TWIN_ROOT / "outputs"
INBOX_DIR = TWIN_ROOT / "inbox"
SCRATCH_DIR = TWIN_ROOT / "scratch"
DOCS_DIR = PROJECT_ROOT / "docs"
LOGS_DIR = TWIN_ROOT / "logs"  # HTTP access logs — outside twin fs_read scope

# ── Infrastructure ──────────────────────────────────────────────
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_COLLECTION = "twin_knowledge"
QDRANT_VECTOR_SIZE = 768  # nomic-embed-text dimensions

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "localhost")
OLLAMA_PORT = int(os.getenv("OLLAMA_PORT", "11434"))
OLLAMA_EMBED_MODEL = "nomic-embed-text"

# ── API Keys (from .env) ───────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
COMPOSIO_API_KEY = os.getenv("COMPOSIO_API_KEY", "")
COMPOSIO_MCP_URL = os.getenv("COMPOSIO_MCP_URL", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_ALLOWED_USER_ID = os.getenv("TELEGRAM_ALLOWED_USER_ID", "")

# ── Operational limits ──────────────────────────────────────────
MAX_WORKING_MEMORY_TOKENS = 3000  # per file, for archival threshold
MAX_TOOL_CALLS_PER_TURN = 10
CONVERSATION_MAX_TURNS = 50

# ── Misc ───────────────────────────────────────────────────────
QDRANT_DEDUP_THRESHOLD = 0.92  # Cosine similarity above this = near-duplicate
