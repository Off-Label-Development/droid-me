"""Unit tests for twin.interfaces.telegram_bot.

Tests message splitting, pending approval state, and the handle_update
dispatcher. All HTTP calls to the Telegram API are mocked.
"""

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import twin.interfaces.telegram_bot as bot_module
from twin.config.settings import MODEL_HAIKU, MODEL_SONNET
from twin.interfaces.telegram_bot import (
    MAX_MESSAGE_LENGTH,
    PendingApproval,
    _split_message,
    _format_context_window,
    _get_context_status,
    format_context_report,
    create_pending,
    pop_pending,
    handle_update,
    send_message,
    send_notification,
    send_typing,
    answer_callback,
    register_webhook,
    send_approval_request,
)


# ── Fixtures ──────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def reset_pending_state():
    """Clear pending approvals between tests to avoid state leakage."""
    bot_module._pending.clear()
    bot_module._counter = 0
    yield
    bot_module._pending.clear()
    bot_module._counter = 0


@pytest.fixture(autouse=True)
def set_allowed_user(monkeypatch):
    """Set a deterministic allowed user ID for all tests."""
    monkeypatch.setattr(bot_module, "_ALLOWED_USER_ID", 99999)


# ── _split_message ────────────────────────────────────────────────


class TestSplitMessage:
    def test_short_message_is_not_split(self):
        text = "Short message."
        assert _split_message(text) == [text]

    def test_message_at_max_length_is_not_split(self):
        text = "x" * MAX_MESSAGE_LENGTH
        assert len(_split_message(text)) == 1

    def test_long_message_is_split(self):
        text = "word " * 1000  # ~5000 chars
        chunks = _split_message(text)
        assert len(chunks) > 1

    def test_each_chunk_within_max_length(self):
        text = "paragraph one\n\nparagraph two\n\n" * 200
        for chunk in _split_message(text):
            assert len(chunk) <= MAX_MESSAGE_LENGTH

    def test_splits_at_double_newline(self):
        part1 = "a" * (MAX_MESSAGE_LENGTH - 10)
        text = part1 + "\n\n" + "b" * 100
        chunks = _split_message(text)
        assert len(chunks) == 2
        assert "b" * 100 in chunks[1]

    def test_splits_at_single_newline_when_no_double(self):
        part1 = "a" * (MAX_MESSAGE_LENGTH - 5) + "\n"
        text = part1 + "b" * 100
        chunks = _split_message(text)
        assert len(chunks) == 2

    def test_empty_string_returns_single_chunk(self):
        assert _split_message("") == [""]


# ── create_pending / pop_pending ──────────────────────────────────


class TestPendingApprovals:
    def test_create_pending_returns_id(self):
        pid = create_pending(
            tool_name="fs_write",
            tool_input={"filepath": "a.md", "content": "x"},
            tool_use_id="tu_001",
            context="Write file a.md",
            messages=[],
            system_prompt="sys",
            chat_id=99999,
        )
        assert pid.startswith("ap_")

    def test_create_pending_stores_data(self):
        pid = create_pending("fs_write", {}, "tu_001", "ctx", [], "sys", 99999)
        pending = bot_module._pending[pid]
        assert pending.tool_name == "fs_write"
        assert pending.chat_id == 99999

    def test_pop_pending_removes_entry(self):
        pid = create_pending("fs_write", {}, "tu_001", "ctx", [], "sys", 99999)
        result = pop_pending(pid)
        assert result is not None
        assert pid not in bot_module._pending

    def test_pop_pending_returns_none_for_missing_id(self):
        result = pop_pending("ap_nonexistent")
        assert result is None

    def test_create_pending_increments_counter(self):
        pid1 = create_pending("tool1", {}, "tu_001", "ctx", [], "sys", 99999)
        pid2 = create_pending("tool2", {}, "tu_002", "ctx", [], "sys", 99999)
        assert pid1 != pid2

    def test_messages_snapshot_is_a_copy(self):
        original = [{"role": "user", "content": "hi"}]
        pid = create_pending("tool", {}, "tu_001", "ctx", original, "sys", 99999)
        original.append({"role": "assistant", "content": "bye"})
        # The snapshot should not see the mutation
        assert len(bot_module._pending[pid].messages_snapshot) == 1


# ── send_message ─────────────────────────────────────────────────


class TestSendMessage:
    @pytest.mark.asyncio
    async def test_sends_message(self):
        mock_post_result = {"ok": True, "result": {"message_id": 1}}
        with patch.object(bot_module, "_post", new=AsyncMock(return_value=mock_post_result)):
            result = await send_message(99999, "Hello!")
        assert result["ok"] is True

    @pytest.mark.asyncio
    async def test_retries_without_parse_mode_on_failure(self):
        # First call fails, second call succeeds
        fail_result = {"ok": False, "error_code": 400}
        success_result = {"ok": True}
        mock_post = AsyncMock(side_effect=[fail_result, success_result])
        with patch.object(bot_module, "_post", new=mock_post):
            result = await send_message(99999, "**bad markdown**")
        assert mock_post.call_count == 2
        assert result["ok"] is True

    @pytest.mark.asyncio
    async def test_splits_long_message_into_chunks(self):
        long_text = "word " * 2000  # > 4000 chars
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            await send_message(99999, long_text)
        assert mock_post.call_count > 1


# ── handle_update — routing ───────────────────────────────────────


def _update(user_id: int = 99999, text: str = "hello", chat_id: int = 99999) -> dict:
    return {
        "update_id": 1,
        "message": {
            "message_id": 42,
            "from": {"id": user_id, "first_name": "the user"},
            "chat": {"id": chat_id, "type": "private"},
            "text": text,
        },
    }


class TestHandleUpdate:
    @pytest.mark.asyncio
    async def test_rejects_unauthorized_user(self):
        result = await handle_update(_update(user_id=111111))
        assert result["status"] == "rejected"
        assert result["reason"] == "unauthorized"

    @pytest.mark.asyncio
    async def test_ignores_update_with_no_message(self):
        result = await handle_update({"update_id": 1})
        assert result["status"] == "ignored"

    @pytest.mark.asyncio
    async def test_ignores_message_with_no_text(self):
        update = {"update_id": 1, "message": {"from": {"id": 99999}, "chat": {"id": 99999}}}
        result = await handle_update(update)
        assert result["status"] == "ignored"
        assert result["reason"] == "no text"

    @pytest.mark.asyncio
    async def test_start_command(self):
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(_update(text="/start"))
        assert result["status"] == "ok"
        assert result.get("command") == "start"

    @pytest.mark.asyncio
    async def test_status_command(self):
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(_update(text="/status"))
        assert result["status"] == "ok"
        assert result.get("command") == "status"

    @pytest.mark.asyncio
    async def test_help_command(self):
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(_update(text="/help"))
        assert result["status"] == "ok"
        assert result.get("command") == "help"

    @pytest.mark.asyncio
    async def test_routes_to_agent_fn(self):
        agent_fn = AsyncMock(return_value="Agent response here.")
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(_update(text="What's the weather?"), agent_fn=agent_fn)
        agent_fn.assert_called_once_with("What's the weather?")
        assert result["status"] == "ok"

    @pytest.mark.asyncio
    async def test_no_agent_fn_returns_error(self):
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(_update(text="hello"), agent_fn=None)
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_reload_command_with_admin_commands(self):
        reload_fn = MagicMock(return_value={"system_prompt_chars": 500})
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(
                _update(text="/reload"),
                admin_commands={"reload": reload_fn},
            )
        reload_fn.assert_called_once()
        assert result["status"] == "ok"
        assert result.get("command") == "reload"

    @pytest.mark.asyncio
    async def test_clear_command_with_admin_commands(self):
        clear_fn = MagicMock(return_value={"status": "cleared"})
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(
                _update(text="/clear"),
                admin_commands={"clear": clear_fn},
            )
        clear_fn.assert_called_once()
        assert result["status"] == "ok"

    @pytest.mark.asyncio
    async def test_model_command_switches_model(self):
        model_fn = MagicMock(return_value={"alias": "haiku", "model": MODEL_HAIKU})
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(
                _update(text="/model haiku"),
                admin_commands={"model": model_fn},
            )
        model_fn.assert_called_once_with("haiku")
        assert result["status"] == "ok"

    @pytest.mark.asyncio
    async def test_model_command_missing_arg(self):
        model_fn = MagicMock()
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(
                _update(text="/model"),
                admin_commands={"model": model_fn},
            )
        model_fn.assert_not_called()
        assert result.get("detail") == "missing_arg"

    @pytest.mark.asyncio
    async def test_model_command_error_response(self):
        model_fn = MagicMock(return_value={"error": "Unknown model 'typo'"})
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(
                _update(text="/model typo"),
                admin_commands={"model": model_fn},
            )
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_agent_fn_exception_handled(self):
        agent_fn = AsyncMock(side_effect=RuntimeError("agent crash"))
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(_update(text="hello"), agent_fn=agent_fn)
        assert result["status"] == "error"
        assert "agent crash" in result["reason"]

    @pytest.mark.asyncio
    async def test_empty_agent_response_handled(self):
        agent_fn = AsyncMock(return_value="")
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await handle_update(_update(text="hello"), agent_fn=agent_fn)
        assert result["status"] == "ok"

    @pytest.mark.asyncio
    async def test_callback_query_routes_to_handle_callback(self):
        update = {
            "update_id": 1,
            "callback_query": {
                "id": "cb_001",
                "from": {"id": 111111},  # unauthorized
                "data": "approve:ap_1",
                "message": {"chat": {"id": 99999}, "message_id": 5},
            },
        }
        result = await handle_update(update)
        assert result["status"] == "rejected"


# ── send_notification ────────────────────────────────────────────


class TestSendNotification:
    @pytest.mark.asyncio
    async def test_sends_fyi_message(self):
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await send_notification(99999, "fs_write")
        mock_post.assert_called_once()
        call_args = mock_post.call_args
        assert "fs_write" in str(call_args)


# ── register_webhook ─────────────────────────────────────────────


class TestRegisterWebhook:
    @pytest.mark.asyncio
    async def test_registers_webhook(self):
        mock_post = AsyncMock(return_value={"ok": True, "description": "Webhook was set"})
        with patch.object(bot_module, "_post", new=mock_post):
            result = await register_webhook("https://example.com/telegram")
        mock_post.assert_called_once()
        assert result["ok"] is True

    @pytest.mark.asyncio
    async def test_includes_secret_token_when_provided(self):
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            await register_webhook("https://example.com/telegram", secret_token="my-secret")
        payload = mock_post.call_args.args[1]
        assert payload.get("secret_token") == "my-secret"

    @pytest.mark.asyncio
    async def test_omits_secret_token_when_empty(self):
        mock_post = AsyncMock(return_value={"ok": True})
        with patch.object(bot_module, "_post", new=mock_post):
            await register_webhook("https://example.com/telegram", secret_token="")
        payload = mock_post.call_args.args[1]
        assert "secret_token" not in payload


# ── _format_context_window ────────────────────────────────────────


class TestFormatContextWindow:
    def test_millions(self):
        assert _format_context_window(1_000_000) == "1M"

    def test_large_millions(self):
        assert _format_context_window(2_000_000) == "2M"

    def test_thousands(self):
        assert _format_context_window(200_000) == "200K"

    def test_small_number(self):
        assert _format_context_window(500) == "500"


# ── _get_context_status ───────────────────────────────────────────


class TestGetContextStatus:
    def test_clean_below_25(self):
        assert _get_context_status(0.0) == "✅ Clean"
        assert _get_context_status(24.9) == "✅ Clean"

    def test_flag_at_25(self):
        status = _get_context_status(25.0)
        assert "FLAG" in status

    def test_flag_below_50(self):
        status = _get_context_status(49.9)
        assert "FLAG" in status

    def test_escalate_at_50(self):
        status = _get_context_status(50.0)
        assert "ESCALATE" in status

    def test_escalate_below_75(self):
        status = _get_context_status(74.9)
        assert "ESCALATE" in status

    def test_hard_stop_at_75(self):
        status = _get_context_status(75.0)
        assert "HARD STOP" in status

    def test_hard_stop_above_75(self):
        status = _get_context_status(90.0)
        assert "HARD STOP" in status


# ── format_context_report ─────────────────────────────────────────


class TestFormatContextReport:
    def _sample_stats(self, **overrides) -> dict:
        base = {
            "total_input_tokens": 241_832,
            "total_output_tokens": 22_415,
            "context_window": 1_000_000,
            "percent_used": 26.4,
            "model": MODEL_SONNET,
        }
        base.update(overrides)
        return base

    def test_contains_input_tokens(self):
        report = format_context_report(self._sample_stats())
        assert "241,832" in report

    def test_contains_output_tokens(self):
        report = format_context_report(self._sample_stats())
        assert "22,415" in report

    def test_contains_total_tokens(self):
        report = format_context_report(self._sample_stats())
        assert "264,247" in report

    def test_contains_percent_used(self):
        report = format_context_report(self._sample_stats())
        assert "26.4%" in report

    def test_contains_model_name(self):
        report = format_context_report(self._sample_stats())
        assert MODEL_SONNET in report

    def test_contains_window_label(self):
        report = format_context_report(self._sample_stats())
        assert "1M" in report

    def test_status_flag_tier(self):
        report = format_context_report(self._sample_stats(percent_used=26.4))
        assert "FLAG" in report

    def test_status_clean_tier(self):
        report = format_context_report(self._sample_stats(percent_used=10.0))
        assert "✅ Clean" in report

    def test_status_escalate_tier(self):
        report = format_context_report(self._sample_stats(percent_used=60.0))
        assert "ESCALATE" in report

    def test_status_hard_stop_tier(self):
        report = format_context_report(self._sample_stats(percent_used=80.0))
        assert "HARD STOP" in report

    def test_haiku_200k_window(self):
        report = format_context_report(self._sample_stats(context_window=200_000))
        assert "200K" in report

    def test_status_line_includes_model_and_window(self):
        report = format_context_report(self._sample_stats(percent_used=26.4))
        # The Status: line must embed model name and context window
        status_line = [ln for ln in report.splitlines() if "Status:" in ln][0]
        assert MODEL_SONNET in status_line
        assert "1M" in status_line

    def test_status_line_includes_model_and_window_for_clean_tier(self):
        report = format_context_report(self._sample_stats(percent_used=10.0))
        status_line = [ln for ln in report.splitlines() if "Status:" in ln][0]
        assert MODEL_SONNET in status_line
        assert "1M" in status_line

    def test_missing_fields_use_defaults(self):
        report = format_context_report({})
        assert "0 tokens" in report


# ── handle_update — /context command ─────────────────────────────


class TestContextCommand:
    @pytest.mark.asyncio
    async def test_context_command_no_agent_invoked(self):
        """Agent fn must not be called when /context is issued."""
        import json as _json
        agent_fn = AsyncMock(return_value="should not be called")
        mock_post = AsyncMock(return_value={"ok": True})
        fake_stats = {
            "total_input_tokens": 100,
            "total_output_tokens": 50,
            "context_window": 1_000_000,
            "percent_used": 0.0,
            "model": MODEL_SONNET,
        }
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_path.read_text.return_value = _json.dumps(fake_stats)
        with (
            patch.object(bot_module, "_post", new=mock_post),
            patch.object(bot_module, "SESSION_STATS_PATH", mock_path),
        ):
            result = await handle_update(_update(text="/context"), agent_fn=agent_fn)
        agent_fn.assert_not_called()
        assert result["status"] == "ok"
        assert result["command"] == "context"

    @pytest.mark.asyncio
    async def test_context_command_sends_report(self):
        """The message sent to Telegram must contain expected token counts."""
        import json as _json
        mock_post = AsyncMock(return_value={"ok": True})
        fake_stats = {
            "total_input_tokens": 241_832,
            "total_output_tokens": 22_415,
            "context_window": 1_000_000,
            "percent_used": 26.4,
            "model": MODEL_SONNET,
        }
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_path.read_text.return_value = _json.dumps(fake_stats)
        with (
            patch.object(bot_module, "_post", new=mock_post),
            patch.object(bot_module, "SESSION_STATS_PATH", mock_path),
        ):
            await handle_update(_update(text="/context"))
        sent_text = mock_post.call_args.args[1]["text"]
        assert "241,832" in sent_text
        assert "26.4%" in sent_text

    @pytest.mark.asyncio
    async def test_context_command_when_no_stats_file(self):
        """Returns a graceful message when session_stats.json doesn't exist yet."""
        mock_post = AsyncMock(return_value={"ok": True})
        mock_path = MagicMock()
        mock_path.exists.return_value = False
        with (
            patch.object(bot_module, "_post", new=mock_post),
            patch.object(bot_module, "SESSION_STATS_PATH", mock_path),
        ):
            result = await handle_update(_update(text="/context"))
        assert result["status"] == "ok"
        assert result["command"] == "context"
        sent_text = mock_post.call_args.args[1]["text"]
        assert "No session stats" in sent_text

    @pytest.mark.asyncio
    async def test_context_command_handles_read_error_gracefully(self):
        """Returns an error message rather than raising when the file can't be read."""
        mock_post = AsyncMock(return_value={"ok": True})
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_path.read_text.side_effect = OSError("disk error")
        with (
            patch.object(bot_module, "_post", new=mock_post),
            patch.object(bot_module, "SESSION_STATS_PATH", mock_path),
        ):
            result = await handle_update(_update(text="/context"))
        assert result["status"] == "ok"
        assert result["command"] == "context"
        sent_text = mock_post.call_args.args[1]["text"]
        assert "Could not read" in sent_text
