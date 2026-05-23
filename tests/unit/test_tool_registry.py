"""Unit tests for twin.agent.tool_registry.

Covers:
- classify_tool() returns correct trust level for each category
- Manual TOOL_OVERRIDES take priority over pattern matching
- should_proceed() returns correct (bool, message) tuples
- audit_tools() runs without error (smoke test)
"""

import pytest

from twin.agent.tool_registry import (
    TOOL_OVERRIDES,
    classify_tool,
    should_proceed,
    audit_tools,
)


# ── classify_tool ───────────────────────────────────────────────


class TestClassifyTool:
    # Pattern-matched autonomous tools
    @pytest.mark.parametrize("tool_name", [
        "tavily_search",
        "qdrant_search",
        "fs_list",
        "fs_read",
        "GITHUB_GET_ISSUE",
        "find_document",
    ])
    def test_autonomous_tools(self, tool_name: str):
        assert classify_tool(tool_name) == "autonomous"

    # Pattern-matched draft_notify tools
    @pytest.mark.parametrize("tool_name", [
        "fs_write",
        "qdrant_upsert",
        "GITHUB_CREATE_BRANCH",
    ])
    def test_draft_notify_tools(self, tool_name: str):
        assert classify_tool(tool_name) == "draft_notify"

    # Pattern-matched approval_required tools
    @pytest.mark.parametrize("tool_name", [
        "GMAIL_SEND_EMAIL",
        "GITHUB_CREATE_PULL_REQUEST",
        "GITHUB_POST_COMMENT",
        "publish_update",
        "reply_message",
    ])
    def test_approval_required_tools(self, tool_name: str):
        assert classify_tool(tool_name) == "approval_required"

    # Pattern-matched blocked tools
    @pytest.mark.parametrize("tool_name", [
        "GITHUB_DELETE_BRANCH",
        "GITHUB_MERGE_PR",
        "remove_file",
    ])
    def test_blocked_tools(self, tool_name: str):
        assert classify_tool(tool_name) == "blocked"

    # Default for unknown tools
    def test_unknown_tool_defaults_to_approval_required(self):
        assert classify_tool("TOTALLY_UNKNOWN_TOOL_XYZ_999") == "approval_required"

    # Manual overrides take priority
    def test_override_github_create_issue_is_autonomous(self):
        assert classify_tool("GITHUB_CREATE_ISSUE") == "autonomous"

    def test_override_gmail_get_email_body_is_draft_notify(self):
        assert classify_tool("GMAIL_GET_EMAIL_BODY") == "draft_notify"

    def test_override_qdrant_delete_points_is_blocked(self):
        assert classify_tool("qdrant_delete_points") == "blocked"

    def test_override_github_close_issue_is_blocked(self):
        assert classify_tool("GITHUB_CLOSE_ISSUE") == "blocked"

    def test_all_overrides_are_covered(self):
        """Every entry in TOOL_OVERRIDES is correctly classified."""
        for tool_name, expected_level in TOOL_OVERRIDES.items():
            assert classify_tool(tool_name) == expected_level


# ── should_proceed ──────────────────────────────────────────────


class TestShouldProceed:
    def test_autonomous_returns_true_no_message(self):
        can_proceed, message = should_proceed("tavily_search")
        assert can_proceed is True
        assert message is None

    def test_draft_notify_returns_true_with_message(self):
        can_proceed, message = should_proceed("fs_write")
        assert can_proceed is True
        assert message is not None
        assert "fs_write" in message

    def test_approval_required_returns_false_with_prompt(self):
        can_proceed, message = should_proceed("GMAIL_SEND_EMAIL")
        assert can_proceed is False
        assert message is not None
        assert "GMAIL_SEND_EMAIL" in message

    def test_blocked_returns_false_no_message(self):
        can_proceed, message = should_proceed("GITHUB_DELETE_BRANCH")
        assert can_proceed is False
        assert message is None

    def test_unknown_tool_requires_approval(self):
        can_proceed, message = should_proceed("UNKNOWN_TOOL_123")
        assert can_proceed is False
        assert message is not None


# ── audit_tools ─────────────────────────────────────────────────


class TestAuditTools:
    def test_audit_tools_runs_without_error(self, capsys):
        tools = [
            type("Tool", (), {"name": "tavily_search"})(),
            type("Tool", (), {"name": "fs_write"})(),
            type("Tool", (), {"name": "UNKNOWN_TOOL"})(),
        ]
        audit_tools(tools)  # Should not raise
        captured = capsys.readouterr()
        assert "tavily_search" in captured.out
        assert "fs_write" in captured.out

    def test_audit_tools_handles_string_tools(self, capsys):
        """audit_tools() falls back to str(tool) when tool has no .name attr."""
        audit_tools(["plain_string_tool"])
        captured = capsys.readouterr()
        assert "plain_string_tool" in captured.out
