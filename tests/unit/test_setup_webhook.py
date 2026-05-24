"""Unit tests for twin.triggers.setup_webhook.

Tests the main() async entry point with mocked Telegram API functions
and environment variables — no real Telegram calls made.
"""

import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestSetupWebhookMain:
    @pytest.mark.asyncio
    async def test_exits_when_no_token(self, monkeypatch):
        """main() exits with code 1 when TELEGRAM_BOT_TOKEN is not set."""
        import twin.triggers.setup_webhook as sw
        monkeypatch.setattr(sw, "TELEGRAM_BOT_TOKEN", "")

        with pytest.raises(SystemExit) as exc_info:
            await sw.main()
        assert exc_info.value.code == 1

    @pytest.mark.asyncio
    async def test_uses_argv_url_when_provided(self, monkeypatch):
        """When sys.argv has a URL arg, main() uses it without prompting."""
        import twin.triggers.setup_webhook as sw
        monkeypatch.setattr(sw, "TELEGRAM_BOT_TOKEN", "test-token")
        monkeypatch.setattr(sw, "TELEGRAM_ALLOWED_USER_ID", "")

        mock_register = AsyncMock(return_value={"ok": True})
        mock_info = AsyncMock(return_value={"url": "https://example.com/telegram"})

        with (
            patch.object(sw, "register_webhook", mock_register),
            patch.object(sw, "get_webhook_info", mock_info),
            patch.object(sys, "argv", ["setup_webhook.py", "https://custom.example.com/telegram"]),
            patch.dict("os.environ", {"TELEGRAM_WEBHOOK_SECRET": "existing-secret"}),
        ):
            await sw.main()

        mock_register.assert_called_once_with(
            "https://custom.example.com/telegram",
            secret_token="existing-secret",
        )

    @pytest.mark.asyncio
    async def test_generates_secret_when_not_set(self, monkeypatch):
        """main() generates a webhook secret when TELEGRAM_WEBHOOK_SECRET is not in env."""
        import twin.triggers.setup_webhook as sw
        monkeypatch.setattr(sw, "TELEGRAM_BOT_TOKEN", "test-token")
        monkeypatch.setattr(sw, "TELEGRAM_ALLOWED_USER_ID", "")

        mock_register = AsyncMock(return_value={"ok": True})
        mock_info = AsyncMock(return_value={"url": "https://example.com/telegram"})

        with (
            patch.object(sw, "register_webhook", mock_register),
            patch.object(sw, "get_webhook_info", mock_info),
            patch.object(sys, "argv", ["setup_webhook.py", "https://example.com/telegram"]),
            patch.dict("os.environ", {}, clear=True),  # No env vars
        ):
            await sw.main()

        # register_webhook should have been called with a generated token
        call_kwargs = mock_register.call_args
        secret = call_kwargs.kwargs.get("secret_token") or call_kwargs.args[1]
        assert len(secret) > 0  # A token was generated

    @pytest.mark.asyncio
    async def test_sends_test_message_when_user_id_set(self, monkeypatch):
        """main() sends a Telegram test message when TELEGRAM_ALLOWED_USER_ID is configured."""
        import twin.triggers.setup_webhook as sw
        monkeypatch.setattr(sw, "TELEGRAM_BOT_TOKEN", "test-token")
        monkeypatch.setattr(sw, "TELEGRAM_ALLOWED_USER_ID", "99999")

        mock_register = AsyncMock(return_value={"ok": True})
        mock_info = AsyncMock(return_value={"url": "https://example.com/telegram"})
        mock_send = AsyncMock(return_value={"ok": True})

        with (
            patch.object(sw, "register_webhook", mock_register),
            patch.object(sw, "get_webhook_info", mock_info),
            patch.object(sw, "send_message", mock_send),
            patch.object(sys, "argv", ["setup_webhook.py", "https://example.com/telegram"]),
            patch.dict("os.environ", {"TELEGRAM_WEBHOOK_SECRET": "secret"}),
        ):
            await sw.main()

        mock_send.assert_called_once()
        call_args = mock_send.call_args
        assert call_args.args[0] == 99999  # chat_id

    @pytest.mark.asyncio
    async def test_skips_test_message_when_no_user_id(self, monkeypatch):
        """main() skips test message when TELEGRAM_ALLOWED_USER_ID is empty."""
        import twin.triggers.setup_webhook as sw
        monkeypatch.setattr(sw, "TELEGRAM_BOT_TOKEN", "test-token")
        monkeypatch.setattr(sw, "TELEGRAM_ALLOWED_USER_ID", "")

        mock_register = AsyncMock(return_value={"ok": True})
        mock_info = AsyncMock(return_value={"url": "https://example.com/telegram"})
        mock_send = AsyncMock(return_value={"ok": True})

        with (
            patch.object(sw, "register_webhook", mock_register),
            patch.object(sw, "get_webhook_info", mock_info),
            patch.object(sw, "send_message", mock_send),
            patch.object(sys, "argv", ["setup_webhook.py", "https://example.com/telegram"]),
            patch.dict("os.environ", {"TELEGRAM_WEBHOOK_SECRET": "secret"}),
        ):
            await sw.main()

        mock_send.assert_not_called()
