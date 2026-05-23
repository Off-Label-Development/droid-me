"""Unit tests for twin.agent.dispatcher.ModelClient.

Tests the Anthropic SDK wrapper with a mocked anthropic.Anthropic client.
No real API calls are made.
"""

import pytest

from twin.agent.dispatcher import (
    ModelClient,
    ModelTier,
    _is_mcp_error,
    _mcp_error_message,
    route_for_batch,
    route_task,
)
from twin.config.settings import MODEL_HAIKU, MODEL_OPUS, MODEL_SONNET


# ── ModelTier ───────────────────────────────────────────────────


class TestModelTier:
    def test_haiku_value_matches_settings(self):
        assert ModelTier.HAIKU.value == MODEL_HAIKU

    def test_sonnet_value_matches_settings(self):
        assert ModelTier.SONNET.value == MODEL_SONNET

    def test_opus_value_matches_settings(self):
        assert ModelTier.OPUS.value == MODEL_OPUS


# ── route_task ──────────────────────────────────────────────────


class TestRouteTask:
    """route_task() must pick the cheapest sufficient model."""

    @pytest.mark.parametrize("task_type", ["classify", "route", "extract_simple", "summarize_short"])
    def test_haiku_tasks_route_to_haiku(self, task_type: str):
        assert route_task(task_type) == ModelTier.HAIKU

    @pytest.mark.parametrize("task_type", ["architecture", "strategy", "debug_complex", "analysis_deep"])
    def test_opus_tasks_route_to_opus(self, task_type: str):
        assert route_task(task_type) == ModelTier.OPUS

    def test_general_task_routes_to_sonnet(self):
        assert route_task("general") == ModelTier.SONNET

    def test_unknown_task_routes_to_sonnet(self):
        assert route_task("write_report") == ModelTier.SONNET

    def test_complex_task_routes_to_opus(self):
        assert route_task("general", complexity="complex") == ModelTier.OPUS

    def test_haiku_task_with_complex_flag_still_routes_to_haiku(self):
        # Haiku tasks short-circuit before the complexity check
        assert route_task("classify", complexity="complex") == ModelTier.HAIKU

    def test_default_arguments_route_to_sonnet(self):
        assert route_task() == ModelTier.SONNET


# ── route_for_batch ─────────────────────────────────────────────


class TestRouteForBatch:
    def test_returns_sonnet(self):
        assert route_for_batch() == ModelTier.SONNET


# ── _mcp_error_message ──────────────────────────────────────────


class TestMcpErrorMessage:
    def test_extracts_message_from_body_dict(self):
        import anthropic

        err = anthropic.BadRequestError.__new__(anthropic.BadRequestError)
        err.body = {"error": {"message": "Error while communicating with MCP server."}}
        assert "MCP server" in _mcp_error_message(err)

    def test_falls_back_to_str_when_body_missing(self):
        import anthropic

        err = anthropic.BadRequestError.__new__(anthropic.BadRequestError)
        err.body = None
        result = _mcp_error_message(err)
        assert isinstance(result, str)


# ── _is_mcp_error ───────────────────────────────────────────────


class TestIsMcpError:
    def test_returns_true_for_mcp_message(self):
        import anthropic

        err = anthropic.BadRequestError.__new__(anthropic.BadRequestError)
        err.body = {"error": {"message": "Error while communicating with MCP server."}}
        assert _is_mcp_error(err) is True

    def test_returns_false_for_non_mcp_message(self):
        import anthropic

        err = anthropic.BadRequestError.__new__(anthropic.BadRequestError)
        err.body = {"error": {"message": "Invalid request: missing required field."}}
        assert _is_mcp_error(err) is False


# ── ModelClient ─────────────────────────────────────────────────


class TestModelClient:
    def test_chat_calls_messages_create(self):
        from unittest.mock import MagicMock, patch
        from types import SimpleNamespace

        mock_response = SimpleNamespace(stop_reason="end_turn", content=[])

        with patch("twin.agent.dispatcher.anthropic.Anthropic") as MockAnthropic:
            instance = MockAnthropic.return_value
            instance.messages.create.return_value = mock_response

            client = ModelClient(api_key="test-key")
            result = client.chat(
                messages=[{"role": "user", "content": "hi"}],
                system="test system",
                model=ModelTier.SONNET,
            )

        instance.messages.create.assert_called_once()
        assert result is mock_response

    def test_chat_uses_sonnet_by_default(self):
        from unittest.mock import MagicMock, patch
        from types import SimpleNamespace

        mock_response = SimpleNamespace(stop_reason="end_turn", content=[])

        with patch("twin.agent.dispatcher.anthropic.Anthropic") as MockAnthropic:
            instance = MockAnthropic.return_value
            instance.messages.create.return_value = mock_response

            client = ModelClient(api_key="test-key")
            client.chat(messages=[{"role": "user", "content": "hi"}])

        call_kwargs = instance.messages.create.call_args.kwargs
        assert call_kwargs.get("model") == ModelTier.SONNET.value

    def test_chat_with_mcp_servers_uses_beta_endpoint(self):
        from unittest.mock import MagicMock, patch
        from types import SimpleNamespace

        mock_response = SimpleNamespace(stop_reason="end_turn", content=[])

        with patch("twin.agent.dispatcher.anthropic.Anthropic") as MockAnthropic:
            instance = MockAnthropic.return_value
            instance.beta.messages.create.return_value = mock_response

            client = ModelClient(api_key="test-key")
            result = client.chat(
                messages=[{"role": "user", "content": "hi"}],
                mcp_servers=[{"type": "url", "url": "https://mcp.example.com"}],
            )

        instance.beta.messages.create.assert_called_once()
        assert result is mock_response

    def test_chat_falls_back_when_mcp_error(self):
        """When the beta MCP call fails with an MCP error, fall back to non-MCP."""
        from unittest.mock import MagicMock, patch
        from types import SimpleNamespace
        import anthropic

        mcp_error = anthropic.BadRequestError.__new__(anthropic.BadRequestError)
        mcp_error.body = {"error": {"message": "Error while communicating with MCP server."}}
        mcp_error.status_code = 400
        mcp_error.request = MagicMock()
        mcp_error.response = MagicMock()

        fallback_response = SimpleNamespace(stop_reason="end_turn", content=[])

        with patch("twin.agent.dispatcher.anthropic.Anthropic") as MockAnthropic:
            instance = MockAnthropic.return_value
            instance.beta.messages.create.side_effect = mcp_error
            instance.messages.create.return_value = fallback_response

            client = ModelClient(api_key="test-key")
            result = client.chat(
                messages=[{"role": "user", "content": "hi"}],
                mcp_servers=[{"type": "url", "url": "https://mcp.example.com"}],
            )

        # Should fall back to standard messages.create
        instance.messages.create.assert_called_once()
        assert result is fallback_response

    def test_chat_reraises_non_mcp_bad_request(self):
        """Non-MCP BadRequestErrors should propagate, not be silenced."""
        from unittest.mock import MagicMock, patch
        import anthropic

        non_mcp_error = anthropic.BadRequestError.__new__(anthropic.BadRequestError)
        non_mcp_error.body = {"error": {"message": "Invalid model specified."}}
        non_mcp_error.status_code = 400
        non_mcp_error.request = MagicMock()
        non_mcp_error.response = MagicMock()

        with patch("twin.agent.dispatcher.anthropic.Anthropic") as MockAnthropic:
            instance = MockAnthropic.return_value
            instance.beta.messages.create.side_effect = non_mcp_error

            client = ModelClient(api_key="test-key")
            with pytest.raises(anthropic.BadRequestError):
                client.chat(
                    messages=[{"role": "user", "content": "hi"}],
                    mcp_servers=[{"type": "url", "url": "https://mcp.example.com"}],
                )
