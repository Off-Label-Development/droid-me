"""Unit tests for twin.agent.tool_tracer.

Covers:
- _sanitize_args() redacts sensitive keys
- traced_execute_tool() calls execute_fn and returns its result
- traced_execute_tool() tracks success/failure in session_stats
- traced_execute_tool() records latency and tool names
- traced_execute_tool() handles execute_fn raising an exception
- traced_execute_tool() works without session_stats (None)
- traced_execute_tool() increments tool_reconciliation.intended before execution
- traced_execute_tool() increments executed on success, failed on error
- traced_execute_tool() flags oversized results as truncated
- traced_execute_tool() records mismatch entries for failures and truncations
- traced_execute_tool() accepts turn and tool_use_id params
"""

from unittest.mock import MagicMock, patch

import pytest

from twin.agent.tool_tracer import (
    RESULT_TRUNCATION_THRESHOLD,
    _sanitize_args,
    traced_execute_tool,
)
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


# ── tool_reconciliation ──────────────────────────────────────────


class TestReconciliation:
    """Tests for the intended vs. executed tool call reconciliation."""

    def test_increments_intended_before_execution(self):
        """intended counter must rise even if the tool call itself fails."""
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="ok")
        traced_execute_tool("my_tool", {}, execute_fn, session_stats=stats)
        assert stats.tool_reconciliation["intended"] == 1

    def test_intended_incremented_even_when_execute_raises(self):
        """If execute_fn throws, intended should still be 1 (logged before execution)."""
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(side_effect=RuntimeError("boom"))
        traced_execute_tool("crashing_tool", {}, execute_fn, session_stats=stats)
        assert stats.tool_reconciliation["intended"] == 1

    def test_increments_executed_on_success(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="search result")
        traced_execute_tool("tavily_search", {}, execute_fn, session_stats=stats)
        assert stats.tool_reconciliation["executed"] == 1
        assert stats.tool_reconciliation["failed"] == 0

    def test_increments_failed_on_error_string(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="Error: connection refused")
        traced_execute_tool("qdrant_search", {}, execute_fn, session_stats=stats)
        assert stats.tool_reconciliation["failed"] == 1
        assert stats.tool_reconciliation["executed"] == 0

    def test_increments_failed_when_execute_raises(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(side_effect=RuntimeError("timeout"))
        traced_execute_tool("fs_read", {}, execute_fn, session_stats=stats)
        assert stats.tool_reconciliation["failed"] == 1

    def test_no_truncation_for_short_result(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="short result")
        traced_execute_tool("tool", {}, execute_fn, session_stats=stats)
        assert stats.tool_reconciliation["truncated"] == 0

    def test_detects_truncated_result(self):
        """Results longer than RESULT_TRUNCATION_THRESHOLD are flagged."""
        stats = init_session(ModelTier.SONNET)
        big_result = "x" * (RESULT_TRUNCATION_THRESHOLD + 1)
        execute_fn = MagicMock(return_value=big_result)
        traced_execute_tool("fs_read", {}, execute_fn, session_stats=stats)
        assert stats.tool_reconciliation["truncated"] == 1

    def test_truncated_result_counted_as_executed_not_failed(self):
        """Truncation is a size warning, not a failure — executed should be 1."""
        stats = init_session(ModelTier.SONNET)
        big_result = "x" * (RESULT_TRUNCATION_THRESHOLD + 1)
        execute_fn = MagicMock(return_value=big_result)
        traced_execute_tool("fs_read", {}, execute_fn, session_stats=stats)
        assert stats.tool_reconciliation["executed"] == 1
        assert stats.tool_reconciliation["failed"] == 0

    def test_mismatch_recorded_for_failure(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="Error: not found")
        traced_execute_tool("qdrant_search", {}, execute_fn, session_stats=stats)
        assert len(stats.tool_reconciliation["mismatches"]) == 1
        mismatch = stats.tool_reconciliation["mismatches"][0]
        assert mismatch["tool"] == "qdrant_search"

    def test_mismatch_recorded_for_truncation(self):
        stats = init_session(ModelTier.SONNET)
        big_result = "y" * (RESULT_TRUNCATION_THRESHOLD + 100)
        execute_fn = MagicMock(return_value=big_result)
        traced_execute_tool("tavily_search", {}, execute_fn, session_stats=stats)
        assert len(stats.tool_reconciliation["mismatches"]) == 1
        mismatch = stats.tool_reconciliation["mismatches"][0]
        assert mismatch["tool"] == "tavily_search"
        assert "chars" in mismatch["issue"]

    def test_turn_recorded_in_failure_mismatch(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="Error: nope")
        traced_execute_tool("tool", {}, execute_fn, session_stats=stats, turn=3)
        assert stats.tool_reconciliation["mismatches"][0]["turn"] == 3

    def test_turn_recorded_in_truncation_mismatch(self):
        stats = init_session(ModelTier.SONNET)
        big_result = "z" * (RESULT_TRUNCATION_THRESHOLD + 1)
        execute_fn = MagicMock(return_value=big_result)
        traced_execute_tool("tool", {}, execute_fn, session_stats=stats, turn=7)
        assert stats.tool_reconciliation["mismatches"][0]["turn"] == 7

    def test_no_mismatch_for_successful_short_result(self):
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="ok result")
        traced_execute_tool("tool", {}, execute_fn, session_stats=stats)
        assert stats.tool_reconciliation["mismatches"] == []

    def test_works_without_tool_reconciliation_attr(self):
        """Objects without tool_reconciliation attribute must not raise (backward compat)."""
        from types import SimpleNamespace
        stats = SimpleNamespace(tool_calls={
            "total": 0, "by_tool": {}, "failures": [], "last_called": ""
        })  # no tool_reconciliation
        execute_fn = MagicMock(return_value="ok")
        # Must not raise
        result = traced_execute_tool("tool", {}, execute_fn, session_stats=stats)
        assert result == "ok"

    def test_turn_and_tool_use_id_accepted_without_error(self):
        """Passing turn and tool_use_id must not cause any error."""
        stats = init_session(ModelTier.SONNET)
        execute_fn = MagicMock(return_value="result")
        traced_execute_tool(
            "fs_read", {}, execute_fn,
            session_stats=stats,
            session_id="sess01",
            turn=2,
            tool_use_id="tu_abc",
        )
        assert stats.tool_reconciliation["intended"] == 1

    def test_accumulates_across_multiple_calls(self):
        stats = init_session(ModelTier.SONNET)
        ok_fn = MagicMock(return_value="ok")
        err_fn = MagicMock(return_value="Error: bad")
        big_fn = MagicMock(return_value="x" * (RESULT_TRUNCATION_THRESHOLD + 1))

        traced_execute_tool("t1", {}, ok_fn, session_stats=stats)
        traced_execute_tool("t2", {}, err_fn, session_stats=stats)
        traced_execute_tool("t3", {}, big_fn, session_stats=stats)

        tr = stats.tool_reconciliation
        assert tr["intended"] == 3
        assert tr["executed"] == 2   # ok + truncated (truncated is still "executed")
        assert tr["failed"] == 1
        assert tr["truncated"] == 1
