"""Integration tests for twin.agent.main.process_response and build_mcp_servers.

Tests the tool-use dispatch loop end-to-end using mocked ModelClient and
mocked tool implementations — no real API calls or external services.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from twin.agent.dispatcher import ModelTier
from twin.agent.main import process_response, build_mcp_servers, execute_tool
from twin.agent.session_stats import init_session
from twin.config.settings import MODEL_SONNET


# ── Helpers ──────────────────────────────────────────────────────


def _text_response(text: str) -> SimpleNamespace:
    return SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text=text)],
        usage=SimpleNamespace(input_tokens=100, output_tokens=50),
        model=MODEL_SONNET,
    )


def _tool_use_response(tool_name: str, tool_input: dict, tool_id: str = "tu_001") -> SimpleNamespace:
    return SimpleNamespace(
        stop_reason="tool_use",
        content=[
            SimpleNamespace(
                type="tool_use",
                id=tool_id,
                name=tool_name,
                input=tool_input,
            )
        ],
        usage=SimpleNamespace(input_tokens=200, output_tokens=30),
        model=MODEL_SONNET,
    )


# ── process_response — no tool use ──────────────────────────────


class TestProcessResponseNoTools:
    def test_returns_text_when_no_tool_use(self):
        client = MagicMock()
        response = _text_response("Hello, this is my response.")
        messages = []

        text, final_response, alerts = process_response(
            client=client,
            response=response,
            messages=messages,
            system_prompt="sys",
            tools=[],
            mcp_servers=[],
        )

        assert text == "Hello, this is my response."
        assert client.chat.call_count == 0  # No follow-up call needed

    def test_appends_assistant_message_to_history(self):
        client = MagicMock()
        response = _text_response("Final answer")
        messages = [{"role": "user", "content": "Question?"}]

        process_response(client, response, messages, "sys", [], [])

        assert messages[-1] == {"role": "assistant", "content": "Final answer"}

    def test_returns_no_text_response_placeholder(self):
        client = MagicMock()
        # Response with no text blocks
        response = SimpleNamespace(
            stop_reason="end_turn",
            content=[],
            usage=SimpleNamespace(input_tokens=10, output_tokens=0),
        )
        messages = []

        text, _, _ = process_response(client, response, messages, "sys", [], [])
        assert text == "[No text response]"

    def test_returns_empty_alerts_list(self):
        client = MagicMock()
        response = _text_response("ok")
        _, _, alerts = process_response(client, response, [], "sys", [], [])
        assert alerts == []


# ── process_response — with tool use ─────────────────────────────


class TestProcessResponseWithTools:
    def test_executes_tool_and_follows_up(self):
        """One tool-use cycle: Claude asks for a tool, gets result, responds with text."""
        final_response = _text_response("Done using the tool.")
        client = MagicMock()
        client.chat.return_value = final_response

        tool_response = _tool_use_response("tavily_search", {"query": "test"})
        messages = []

        with patch("twin.agent.main.execute_tool", return_value="search result"):
            text, _, _ = process_response(
                client=client,
                response=tool_response,
                messages=messages,
                system_prompt="sys",
                tools=[],
                mcp_servers=[],
            )

        assert text == "Done using the tool."
        assert client.chat.call_count == 1

    def test_adds_tool_result_to_messages(self):
        """The tool result must be appended to the message history."""
        final_response = _text_response("Done.")
        client = MagicMock()
        client.chat.return_value = final_response

        tool_response = _tool_use_response("fs_read", {"filepath": "a.md"})
        messages = []

        with patch("twin.agent.main.execute_tool", return_value="file content"):
            process_response(client, tool_response, messages, "sys", [], [])

        # messages should have: [assistant content, user tool_result]
        tool_result_msg = messages[-2]  # user message with tool result
        assert tool_result_msg["role"] == "user"
        assert any(
            item.get("content") == "file content"
            for item in tool_result_msg["content"]
        )

    def test_blocked_tool_returns_denial(self):
        """A blocked tool (e.g. delete) must not be executed."""
        final_response = _text_response("Cannot do that.")
        client = MagicMock()
        client.chat.return_value = final_response

        tool_response = _tool_use_response("GITHUB_DELETE_BRANCH", {"branch": "main"})
        messages = []

        mock_execute = MagicMock()
        with patch("twin.agent.main.execute_tool", mock_execute):
            process_response(client, tool_response, messages, "sys", [], [])

        # The blocked tool should not be executed
        mock_execute.assert_not_called()

    def test_accumulates_session_stats(self):
        """Session stats should be updated after a tool-use follow-up call."""
        final_response = _text_response("done")
        client = MagicMock()
        client.chat.return_value = final_response

        stats = init_session(ModelTier.SONNET)
        tool_response = _tool_use_response("tavily_search", {"query": "q"})

        with patch("twin.agent.main.execute_tool", return_value="result"):
            process_response(
                client,
                tool_response,
                [],
                "sys",
                [],
                [],
                session_stats=stats,
                model_tier=ModelTier.SONNET,
            )

        # Token counts from the follow-up call (100 input + 50 output from final_response)
        assert stats.total_input_tokens > 0

    def test_tool_loop_uses_passed_model_tier(self):
        """Tool-loop follow-up calls must use the model_tier parameter, not a hardcoded value."""
        final_response = _text_response("done")
        client = MagicMock()
        client.chat.return_value = final_response

        tool_response = _tool_use_response("tavily_search", {"query": "q"})

        with patch("twin.agent.main.execute_tool", return_value="result"):
            process_response(
                client,
                tool_response,
                [],
                "sys",
                tools=[],
                mcp_servers=[],
                model_tier=ModelTier.OPUS,
            )

        call_kwargs = client.chat.call_args.kwargs
        assert call_kwargs.get("model") == ModelTier.OPUS, (
            "Tool-loop follow-up call used wrong model tier"
        )


# ── build_mcp_servers ────────────────────────────────────────────


class TestBuildMcpServers:
    def test_returns_empty_list_when_no_composio_config(self, monkeypatch):
        import twin.agent.main as main_module
        monkeypatch.setattr(main_module, "COMPOSIO_MCP_URL", "")
        monkeypatch.setattr(main_module, "COMPOSIO_API_KEY", "")
        result = build_mcp_servers()
        assert result == []

    def test_returns_mcp_server_config_when_configured(self, monkeypatch):
        import twin.agent.main as main_module
        monkeypatch.setattr(main_module, "COMPOSIO_MCP_URL", "https://mcp.composio.dev/test")
        monkeypatch.setattr(main_module, "COMPOSIO_API_KEY", "test-api-key")
        result = build_mcp_servers()
        assert len(result) == 1
        assert result[0].get("url") == "https://mcp.composio.dev/test"
