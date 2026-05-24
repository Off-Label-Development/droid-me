"""Integration tests for the execute_tool() dispatch function in main.py.

Tests the multi-module flow: execute_tool() → TOOL_IMPLEMENTATIONS → real
tool functions. External dependencies (Qdrant, Tavily) are mocked; filesystem
tools exercise real I/O against a patched tmp directory.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import twin.agent.tools_filesystem as fs_module
from twin.agent.main import execute_tool, TOOL_IMPLEMENTATIONS


# ── Filesystem tool integration ──────────────────────────────────


@pytest.fixture(autouse=True)
def patch_fs_roots(tmp_path: Path, monkeypatch):
    """Redirect filesystem roots to tmp_path so tests are hermetic."""
    scratch = tmp_path / "scratch"
    docs = tmp_path / "docs"
    scratch.mkdir(parents=True)
    docs.mkdir(parents=True)

    monkeypatch.setattr(fs_module, "WRITABLE_ROOTS", [scratch])
    monkeypatch.setattr(fs_module, "READABLE_ROOTS", [scratch, docs])
    monkeypatch.setattr(fs_module, "TWIN_ROOT", tmp_path)
    monkeypatch.setattr(fs_module, "PROJECT_ROOT", tmp_path)

    return scratch, docs


class TestExecuteToolFilesystem:
    def test_fs_write_then_fs_read_roundtrip(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        target = str(scratch / "roundtrip.md")

        write_result = execute_tool("fs_write", {"filepath": target, "content": "roundtrip content"})
        assert "Written" in write_result

        read_result = execute_tool("fs_read", {"filepath": target})
        assert read_result == "roundtrip content"

    def test_fs_list_shows_written_file(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        execute_tool("fs_write", {"filepath": str(scratch / "listed.md"), "content": "x"})

        list_result = execute_tool("fs_list", {"directory": str(scratch)})
        assert "listed.md" in list_result

    def test_fs_read_missing_file_returns_error_string(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        result = execute_tool("fs_read", {"filepath": str(scratch / "ghost.md")})
        assert "not found" in result.lower() or "File not found" in result


# ── Unknown tool ─────────────────────────────────────────────────


class TestExecuteToolUnknown:
    def test_unknown_tool_returns_error_string(self):
        result = execute_tool("nonexistent_tool_xyz", {})
        assert "Unknown tool" in result
        assert "nonexistent_tool_xyz" in result


# ── Mocked external tool (Qdrant) ────────────────────────────────


class TestExecuteToolQdrant:
    def test_qdrant_search_calls_implementation(self):
        mock_search = MagicMock(return_value="[result 1]")
        with patch.dict(TOOL_IMPLEMENTATIONS, {"qdrant_search": mock_search}):
            result = execute_tool("qdrant_search", {"query": "test query", "limit": 3})

        mock_search.assert_called_once_with(query="test query", limit=3)
        assert result == "[result 1]"

    def test_qdrant_upsert_calls_implementation(self):
        mock_upsert = MagicMock(return_value="Upserted 1 chunk")
        with patch.dict(TOOL_IMPLEMENTATIONS, {"qdrant_upsert": mock_upsert}):
            result = execute_tool(
                "qdrant_upsert",
                {"content": "some text", "source": "test", "domain": "general"},
            )

        mock_upsert.assert_called_once()
        assert result == "Upserted 1 chunk"


# ── Mocked external tool (Tavily) ────────────────────────────────


class TestExecuteToolTavily:
    def test_tavily_search_calls_implementation(self):
        mock_search = MagicMock(return_value="Search results here")
        with patch.dict(TOOL_IMPLEMENTATIONS, {"tavily_search": mock_search}):
            result = execute_tool("tavily_search", {"query": "latest news"})

        mock_search.assert_called_once_with(query="latest news")
        assert result == "Search results here"

    def test_tool_exception_is_caught_and_returned_as_string(self):
        exploding = MagicMock(side_effect=RuntimeError("boom"))
        with patch.dict(TOOL_IMPLEMENTATIONS, {"fs_read": exploding}):
            result = execute_tool("fs_read", {"filepath": "anything"})

        assert "Error executing fs_read" in result
        assert "boom" in result
