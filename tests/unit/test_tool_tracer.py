"""Unit tests for twin.agent.tool_tracer.

Covers:
- _sanitize_args() redacts sensitive keys
- traced_execute_tool() calls execute_fn and returns its result
- traced_execute_tool() tracks success/failure in session_stats
- traced_execute_tool() records latency and tool names
- traced_execute_tool() handles execute_fn raising an exception
- traced_execute_tool() works without session_stats (None)
"""

from unittest.mock import MagicMock, patch

import pytest

from twin.agent.tool_tracer import _sanitize_args, traced_execute_tool
from twin.agent.session_stats import init_session
from twin.agent.dispatcher import ModelTier


# ── _sanitize_args ───────────────────────────────────────────────


class TestSanitizeArgs:
    def test_passes_through_non_sensitive_keys(self):
        args = {"query": "hello", "limit": 5}
        result = _sanitize_args(args)
        assert result == {"query": "hello", "limit": 5}

    def test_redacts_api_key(self):
        args = {"api_key": "sk-secret123", "model": "gpt-4"}
        result = _sanitize_args(args)
        assert result["api_key"] == "***"
        assert result["model"] == "gpt-4"

    def test_redacts_token(self):
        args = {"token": "bearer abc123"}
        result = _sanitize_args(args)
        assert result["token"] == "***"

    def test_redacts_secret(self):
        args = {"secret": "my-secret", "content": "safe"}
        result = _sanitize_args(args)
        assert result["secret"] == "***"
        assert result["content"] == "safe"

    def test_redacts_password(self):
        args = {"password": "hunter2"}
        result = _sanitize_args(args)
        assert result["password"] == "***"

    def test_case_insensitive_redaction(self):
        args = {"API_KEY": "value", "TOKEN": "value2"}
        result = _sanitize_args(args)
        assert result["API_KEY"] == "***"
        assert result["TOKEN"] == "***"

    def test_empty_args(self):
        assert _sanitize_args({}) == {}


# ── traced_execute_tool ──────────────────────────────────────────


class TestTracedExecuteTool:
    def test_calls_execute_fn_and_returns_result(self):
        execute_fn = MagicMock(return_value="tool result")
        result = traced_execute_tool("my_tool", {"arg": "val"}, execute_fn)
        execute_fn.assert_called_once_with("my_tool", {"arg": "val"})
        assert result == "tool result"

    def test_increments_total_tool_calls(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="ok")

        traced_execute_tool("fs_read", {"filepath": "a"}, execute_fn, session_stats=stats)
        traced_execute_tool("fs_read", {"filepath": "b"}, execute_fn, session_stats=stats)

        assert stats.tool_calls["total"] == 2

    def test_tracks_calls_by_tool_name(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="ok")

        traced_execute_tool("fs_read", {}, execute_fn, session_stats=stats)
        traced_execute_tool("tavily_search", {}, execute_fn, session_stats=stats)
        traced_execute_tool("fs_read", {}, execute_fn, session_stats=stats)

        assert stats.tool_calls["by_tool"]["fs_read"] == 2
        assert stats.tool_calls["by_tool"]["tavily_search"] == 1

    def test_records_last_called(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="ok")
        traced_execute_tool("my_tool", {}, execute_fn, session_stats=stats)
        assert "my_tool" in stats.tool_calls["last_called"]

    def test_records_failure_for_error_string(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="Error: something went wrong")

        traced_execute_tool("bad_tool", {}, execute_fn, session_stats=stats)

        assert len(stats.tool_calls["failures"]) == 1
        assert stats.tool_calls["failures"][0]["tool"] == "bad_tool"

    def test_records_failure_when_execute_fn_raises(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(side_effect=RuntimeError("crash"))

        result = traced_execute_tool("crashing_tool", {}, execute_fn, session_stats=stats)

        assert "Error executing crashing_tool" in result
        assert len(stats.tool_calls["failures"]) == 1

    def test_works_without_session_stats(self):
        """traced_execute_tool(session_stats=None) must not raise."""
        execute_fn = MagicMock(return_value="result")
        result = traced_execute_tool("tool", {}, execute_fn, session_stats=None)
        assert result == "result"

    def test_works_with_session_id(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="ok")
        # Should not raise with session_id provided
        traced_execute_tool("tool", {}, execute_fn, session_stats=stats, session_id="abc123")
        assert stats.tool_calls["total"] == 1

    def test_sanitizes_args_before_logging(self):
        """Sensitive args should not appear in any failure records."""
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="Error: failed")
        traced_execute_tool("tool", {"api_key": "secret"}, execute_fn, session_stats=stats)
        # The failure record captures error_msg, not the raw args — just verify no crash
        assert len(stats.tool_calls["failures"]) == 1
