"""Integration tests for twin.agent.main.run_conversation (CLI loop).

Tests the conversation loop with mocked stdin (input()), ModelClient,
and build_system_prompt — no real API calls or file I/O.
"""

import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from twin.agent.dispatcher import ModelTier
from twin.config.settings import MODEL_SONNET


def _text_response(text: str = "Hello from twin.") -> SimpleNamespace:
    return SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text=text)],
        usage=SimpleNamespace(input_tokens=100, output_tokens=50),
        model=MODEL_SONNET,
    )


# ── run_conversation ─────────────────────────────────────────────


class TestRunConversation:
    def _patch_env(self, monkeypatch):
        """Set required env vars and patch ModelClient / system prompt."""
        import twin.agent.main as main_module
        monkeypatch.setattr(main_module, "ANTHROPIC_API_KEY", "test-key")
        monkeypatch.setattr(main_module, "COMPOSIO_MCP_URL", "")
        monkeypatch.setattr(main_module, "COMPOSIO_API_KEY", "")

    def test_exits_when_api_key_missing(self, monkeypatch):
        import twin.agent.main as main_module
        monkeypatch.setattr(main_module, "ANTHROPIC_API_KEY", "")

        with pytest.raises(SystemExit) as exc_info:
            main_module.run_conversation()
        assert exc_info.value.code == 1

    def test_exits_on_quit_command(self, monkeypatch):
        self._patch_env(monkeypatch)

        mock_client = MagicMock()
        mock_client.chat.return_value = _text_response()

        with (
            patch("twin.agent.main.ModelClient", return_value=mock_client),
            patch("twin.agent.main.build_system_prompt", return_value="sys prompt"),
            patch("twin.agent.main.write_stats"),
            patch("builtins.input", return_value="quit"),
        ):
            import twin.agent.main as main_module
            main_module.run_conversation()  # Should return without raising

    def test_exits_on_exit_command(self, monkeypatch):
        self._patch_env(monkeypatch)

        mock_client = MagicMock()
        with (
            patch("twin.agent.main.ModelClient", return_value=mock_client),
            patch("twin.agent.main.build_system_prompt", return_value="sys"),
            patch("twin.agent.main.write_stats"),
            patch("builtins.input", return_value="exit"),
        ):
            import twin.agent.main as main_module
            main_module.run_conversation()

    def test_exits_on_keyboard_interrupt(self, monkeypatch):
        self._patch_env(monkeypatch)

        mock_client = MagicMock()
        with (
            patch("twin.agent.main.ModelClient", return_value=mock_client),
            patch("twin.agent.main.build_system_prompt", return_value="sys"),
            patch("twin.agent.main.write_stats"),
            patch("builtins.input", side_effect=KeyboardInterrupt),
        ):
            import twin.agent.main as main_module
            main_module.run_conversation()  # Should handle gracefully

    def test_clear_command_resets_history(self, monkeypatch):
        self._patch_env(monkeypatch)

        mock_client = MagicMock()
        call_count = [0]

        def mock_input(prompt=""):
            call_count[0] += 1
            if call_count[0] == 1:
                return "clear"
            return "quit"

        with (
            patch("twin.agent.main.ModelClient", return_value=mock_client),
            patch("twin.agent.main.build_system_prompt", return_value="sys"),
            patch("twin.agent.main.write_stats"),
            patch("builtins.input", side_effect=mock_input),
        ):
            import twin.agent.main as main_module
            main_module.run_conversation()  # Should not raise

        # ModelClient.chat should NOT have been called since we only sent "clear" then "quit"
        mock_client.chat.assert_not_called()

    def test_reload_command_rebuilds_system_prompt(self, monkeypatch):
        self._patch_env(monkeypatch)

        mock_client = MagicMock()
        call_count = [0]

        def mock_input(prompt=""):
            call_count[0] += 1
            if call_count[0] == 1:
                return "reload"
            return "quit"

        mock_build = MagicMock(return_value="reloaded prompt")
        with (
            patch("twin.agent.main.ModelClient", return_value=mock_client),
            patch("twin.agent.main.build_system_prompt", mock_build),
            patch("twin.agent.main.write_stats"),
            patch("builtins.input", side_effect=mock_input),
        ):
            import twin.agent.main as main_module
            main_module.run_conversation()

        # build_system_prompt should have been called twice: initial load + reload
        assert mock_build.call_count >= 2

    def test_processes_user_message_and_prints_response(self, monkeypatch, capsys):
        self._patch_env(monkeypatch)

        mock_client = MagicMock()
        mock_client.chat.return_value = _text_response("Hello from twin.")

        call_count = [0]

        def mock_input(prompt=""):
            call_count[0] += 1
            if call_count[0] == 1:
                return "What's the time?"
            return "quit"

        with (
            patch("twin.agent.main.ModelClient", return_value=mock_client),
            patch("twin.agent.main.build_system_prompt", return_value="sys"),
            patch("twin.agent.main.write_stats"),
            patch("builtins.input", side_effect=mock_input),
        ):
            import twin.agent.main as main_module
            main_module.run_conversation()

        captured = capsys.readouterr()
        assert "Hello from twin." in captured.out

    def test_handles_api_error_gracefully(self, monkeypatch, capsys):
        self._patch_env(monkeypatch)

        mock_client = MagicMock()
        mock_client.chat.side_effect = RuntimeError("API unavailable")

        call_count = [0]

        def mock_input(prompt=""):
            call_count[0] += 1
            if call_count[0] == 1:
                return "hello"
            return "quit"

        with (
            patch("twin.agent.main.ModelClient", return_value=mock_client),
            patch("twin.agent.main.build_system_prompt", return_value="sys"),
            patch("twin.agent.main.write_stats"),
            patch("builtins.input", side_effect=mock_input),
        ):
            import twin.agent.main as main_module
            main_module.run_conversation()  # Should not raise

        captured = capsys.readouterr()
        assert "API Error" in captured.out

    def test_skips_empty_input(self, monkeypatch):
        self._patch_env(monkeypatch)

        mock_client = MagicMock()
        call_count = [0]

        def mock_input(prompt=""):
            call_count[0] += 1
            if call_count[0] == 1:
                return ""  # Empty input
            return "quit"

        with (
            patch("twin.agent.main.ModelClient", return_value=mock_client),
            patch("twin.agent.main.build_system_prompt", return_value="sys"),
            patch("twin.agent.main.write_stats"),
            patch("builtins.input", side_effect=mock_input),
        ):
            import twin.agent.main as main_module
            main_module.run_conversation()

        mock_client.chat.assert_not_called()


# ── main() entry point ────────────────────────────────────────────


class TestMain:
    def test_main_calls_run_conversation(self, monkeypatch):
        with patch("twin.agent.main.run_conversation") as mock_run:
            import twin.agent.main as main_module
            main_module.main()
        mock_run.assert_called_once()
