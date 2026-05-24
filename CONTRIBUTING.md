# Contributing to droid-me

This is a personal project. The guidelines below exist to keep the codebase clean and the test suite reliable.

---

## Testing

### Setup

```bash
# Install runtime + test dependencies into your active venv
pip install -r requirements.txt -r requirements-test.txt
```

### Running the suite

```bash
# Full run with coverage (same as CI)
pytest

# Fast run — skip coverage instrumentation
pytest --no-cov -q

# Specific file or directory
pytest tests/unit/test_dispatcher.py -v
pytest tests/unit/ -q
pytest tests/integration/ -q
pytest tests/api/ -q

# Only tests matching a keyword
pytest -k "memory_loader" -v
```

### Coverage

The minimum threshold is **80%** (enforced by `--cov-fail-under=80` in `pytest.ini`). The suite currently achieves ~82%.

After a run, open the HTML report for line-level detail:

```bash
open htmlcov/index.html      # macOS
xdg-open htmlcov/index.html  # Linux
```

---

## Test patterns

### Naming

Use the `test_<function>_<scenario>_<expected_outcome>` pattern:

```python
def test_fs_read_missing_file_returns_error_string():
    ...

def test_accumulate_threshold_crossed_emits_alert():
    ...
```

### Fixtures

Shared fixtures live in `tests/conftest.py`. Use them freely:

| Fixture | What it provides |
|---------|-----------------|
| `tmp_memory_dir` | A temporary `/twin/memories/`-like tree with sample markdown files |
| `tmp_writable_dir` | A scratch directory for filesystem tool tests |
| `mock_text_response` | Minimal Anthropic `Message` stub with `end_turn` stop reason |
| `mock_tool_use_response` | Anthropic `Message` stub with `tool_use` stop reason |
| `mock_model_client` | `MagicMock` `ModelClient` whose `chat()` returns `mock_text_response` |

### Mocking external services

No test should make a real HTTP call. Mock at the client/singleton level:

```python
# Anthropic — mock ModelClient.chat()
from unittest.mock import MagicMock
mock_client = MagicMock()
mock_client.chat.return_value = mock_text_response

# Qdrant — patch the module-level singleton
import twin.agent.tools_qdrant as qdrant_module
with patch.object(qdrant_module, "_client", mock_qdrant_client):
    ...

# Tavily — same pattern
import twin.agent.tools_tavily as tavily_module
with patch.object(tavily_module, "_client", mock_tavily_client):
    ...

# Telegram — patch _post (the single HTTP helper)
import twin.interfaces.telegram_bot as bot_module
with patch.object(bot_module, "_post", new=AsyncMock(return_value={"ok": True})):
    ...
```

### Filesystem tests

**Always** redirect the filesystem roots to `tmp_path` — never touch the real `/twin/` tree:

```python
import twin.agent.tools_filesystem as fs_module

@pytest.fixture(autouse=True)
def patch_fs_roots(tmp_path: Path, monkeypatch):
    scratch = tmp_path / "scratch"
    scratch.mkdir(parents=True)
    monkeypatch.setattr(fs_module, "WRITABLE_ROOTS", [scratch])
    monkeypatch.setattr(fs_module, "READABLE_ROOTS", [scratch])
    monkeypatch.setattr(fs_module, "TWIN_ROOT", tmp_path)
    monkeypatch.setattr(fs_module, "PROJECT_ROOT", tmp_path)
```

### Async tests

Use `@pytest.mark.asyncio` (or omit the decorator — `asyncio_mode = auto` in `pytest.ini` handles it automatically):

```python
async def test_handle_update_start_command():
    with patch.object(bot_module, "_post", new=AsyncMock(return_value={"ok": True})):
        result = await handle_update(_update(text="/start"))
    assert result["status"] == "ok"
```

### Flask endpoint tests

Use the Flask test client via the `app` / `client` fixtures in `tests/api/test_webhook_server.py`. No live server required.

```python
def test_health_returns_200(self, client):
    response = client.get("/health")
    assert response.status_code == 200
```

---

## Code style

- **Python 3.11+** with type hints on all function signatures
- **Docstrings (Numpy-style) ** on all public functions
- No framework dependencies — plain functions with typed inputs/outputs
- Secrets always in `.env`, never in source code

---

## CI

The GitHub Actions workflow in `.github/workflows/tests.yml` runs `pytest` on every push to `main` and on every pull request. PRs that drop coverage below 80% will fail CI.
