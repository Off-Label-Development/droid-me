"""API tests for the Flask webhook server (twin/triggers/webhook_server.py).

Tests the /health and /telegram endpoints using Flask's test client.
All external dependencies (Anthropic API, Telegram, MCP) are mocked so
tests run without any live services.

Test naming: test_<endpoint>_<scenario>_<expected_outcome>
"""

import hmac
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ── App factory fixture ──────────────────────────────────────────


@pytest.fixture
def app():
    """Create a Flask test app with agent state pre-initialised via mocks."""
    import twin.triggers.webhook_server as ws
    from unittest.mock import MagicMock
    import asyncio

    # Create a real event loop so background threads don't fail when the
    # telegram endpoint spawns a daemon thread that calls run_coroutine_threadsafe.
    loop = asyncio.new_event_loop()

    # Patch module-level agent state so the app doesn't need real API keys
    with (
        patch.object(ws, "_client", MagicMock()),
        patch.object(ws, "_system_prompt", "test system prompt"),
        patch.object(ws, "_mcp_servers", []),
        patch.object(ws, "_messages", []),
        patch.object(ws, "_session_stats", _make_session_stats()),
        patch.object(ws, "TELEGRAM_BOT_TOKEN", "test-bot-token"),
        patch.object(ws, "TELEGRAM_WEBHOOK_SECRET", ""),
        patch.object(ws, "_seen_update_ids", set()),
        patch.object(ws, "_event_loop", loop),
    ):
        flask_app = ws.create_app()
        flask_app.config["TESTING"] = True
        yield flask_app

    loop.close()


@pytest.fixture
def client(app):
    """Return a Flask test client."""
    return app.test_client()


def _make_session_stats():
    """Build a minimal SessionStats-like object for the health endpoint."""
    from twin.agent.session_stats import init_session
    from twin.agent.dispatcher import ModelTier
    return init_session(ModelTier.SONNET)


# ── /health ──────────────────────────────────────────────────────


class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_returns_json(self, client):
        response = client.get("/health")
        data = response.get_json()
        assert data is not None

    def test_health_status_is_ok(self, client):
        response = client.get("/health")
        data = response.get_json()
        assert data["status"] == "ok"

    def test_health_includes_agent_flag(self, client):
        response = client.get("/health")
        data = response.get_json()
        assert "agent" in data

    def test_health_includes_history_length(self, client):
        response = client.get("/health")
        data = response.get_json()
        assert "history_length" in data
        assert isinstance(data["history_length"], int)

    def test_health_includes_session_stats(self, client):
        response = client.get("/health")
        data = response.get_json()
        assert "session_stats" in data


# ── /clear ───────────────────────────────────────────────────────


class TestClearEndpoint:
    def test_clear_returns_200(self, client):
        response = client.post("/clear")
        assert response.status_code == 200

    def test_clear_returns_cleared_status(self, client):
        response = client.post("/clear")
        data = response.get_json()
        assert data.get("status") == "cleared"

    def test_clear_writes_reset_stats_to_disk(self, client):
        """session_stats.json must be written with zeroed counts after /clear."""
        with patch("twin.triggers.webhook_server.write_stats") as mock_write:
            client.post("/clear")
        mock_write.assert_called_once()
        stats_arg = mock_write.call_args[0][0]
        assert stats_arg.total_input_tokens == 0
        assert stats_arg.total_output_tokens == 0
        assert stats_arg.turns == 0


# ── /reload ──────────────────────────────────────────────────────


class TestReloadEndpoint:
    def test_reload_returns_200(self, client):
        with patch("twin.triggers.webhook_server.build_system_prompt", return_value="new prompt"):
            response = client.post("/reload")
        assert response.status_code == 200

    def test_reload_returns_reloaded_status(self, client):
        with patch("twin.triggers.webhook_server.build_system_prompt", return_value="new prompt"):
            response = client.post("/reload")
        data = response.get_json()
        assert data.get("status") == "reloaded"

    def test_reload_returns_char_count(self, client):
        with patch("twin.triggers.webhook_server.build_system_prompt", return_value="x" * 42):
            response = client.post("/reload")
        data = response.get_json()
        assert data.get("system_prompt_chars") == 42

    def test_reload_writes_reset_stats_to_disk(self, client):
        """session_stats.json must be written with zeroed counts after /reload."""
        with (
            patch("twin.triggers.webhook_server.build_system_prompt", return_value="new prompt"),
            patch("twin.triggers.webhook_server.write_stats") as mock_write,
        ):
            client.post("/reload")
        mock_write.assert_called_once()
        stats_arg = mock_write.call_args[0][0]
        assert stats_arg.total_input_tokens == 0
        assert stats_arg.total_output_tokens == 0
        assert stats_arg.turns == 0


# ── /model (via Telegram admin command) ─────────────────────────


class TestModelSwitchWritesStats:
    @pytest.mark.asyncio
    async def test_model_switch_writes_reset_stats_to_disk(self):
        """_do_model_switch must persist zeroed session_stats.json when /model is used."""
        import threading
        import twin.triggers.webhook_server as ws
        import twin.interfaces.telegram_bot as bot_module
        from twin.agent.dispatcher import ModelTier

        # Capture the coroutine passed to run_coroutine_threadsafe so we can
        # await it directly in the test without needing a live event loop.
        captured_coro: list = []
        coro_ready = threading.Event()

        def fake_run_coroutine_threadsafe(coro, loop):
            captured_coro.append(coro)
            coro_ready.set()
            mock_future = MagicMock()
            mock_future.result.return_value = {"status": "ok"}
            return mock_future

        with (
            patch.object(ws, "_client", MagicMock()),
            patch.object(ws, "_system_prompt", "test"),
            patch.object(ws, "_mcp_servers", []),
            patch.object(ws, "_messages", []),
            patch.object(ws, "_session_stats", _make_session_stats()),
            patch.object(ws, "_current_model", ModelTier.SONNET),
            patch.object(ws, "TELEGRAM_BOT_TOKEN", "test-bot-token"),
            patch.object(ws, "TELEGRAM_WEBHOOK_SECRET", ""),
            patch.object(ws, "TELEGRAM_ALLOWED_USER_ID", "99999"),
            patch.object(ws, "_seen_update_ids", set()),
            patch.object(ws, "_event_loop", None),
            patch.object(bot_module, "_ALLOWED_USER_ID", 99999),
            patch("twin.triggers.webhook_server.write_stats") as mock_write,
            patch("asyncio.run_coroutine_threadsafe", side_effect=fake_run_coroutine_threadsafe),
            patch("twin.interfaces.telegram_bot._post", new=AsyncMock(return_value={"ok": True})),
            patch("httpx.post"),
        ):
            flask_app = ws.create_app()
            flask_app.config["TESTING"] = True
            with flask_app.test_client() as c:
                c.post(
                    "/telegram",
                    json=_telegram_update(update_id=5001, text="/model haiku"),
                    content_type="application/json",
                )

            # Wait up to 1 s for the background thread to schedule handle_update
            coro_ready.wait(timeout=1.0)
            assert coro_ready.is_set(), "handle_update was never scheduled by the background thread"
            await captured_coro[0]

        mock_write.assert_called()
        stats_arg = mock_write.call_args[0][0]
        assert stats_arg.total_input_tokens == 0
        assert stats_arg.total_output_tokens == 0
        assert stats_arg.turns == 0


# ── /telegram ────────────────────────────────────────────────────


def _telegram_update(update_id: int = 1, text: str = "Hello twin") -> dict:
    """Build a minimal Telegram update payload."""
    return {
        "update_id": update_id,
        "message": {
            "message_id": 42,
            "from": {"id": 99999, "first_name": "the user"},
            "chat": {"id": 99999, "type": "private"},
            "text": text,
        },
    }


class TestTelegramEndpoint:
    def test_telegram_returns_200(self, client):
        with (
            patch("twin.triggers.webhook_server.handle_update", new=AsyncMock(return_value={"status": "ok"})),
            patch("httpx.post"),
        ):
            response = client.post(
                "/telegram",
                json=_telegram_update(),
                content_type="application/json",
            )
        assert response.status_code == 200

    def test_telegram_returns_ok_json(self, client):
        with (
            patch("twin.triggers.webhook_server.handle_update", new=AsyncMock(return_value={"status": "ok"})),
            patch("httpx.post"),
        ):
            response = client.post(
                "/telegram",
                json=_telegram_update(),
                content_type="application/json",
            )
        data = response.get_json()
        assert data.get("ok") is True

    def test_telegram_deduplicates_update_id(self, client):
        """Sending the same update_id twice should return 200 the second time."""
        import twin.triggers.webhook_server as ws

        ws._seen_update_ids.clear()

        with (
            patch("twin.triggers.webhook_server.handle_update", new=AsyncMock(return_value={"status": "ok"})),
            patch("httpx.post"),
        ):
            update = _telegram_update(update_id=777)
            client.post("/telegram", json=update, content_type="application/json")
            response2 = client.post("/telegram", json=update, content_type="application/json")

        assert response2.status_code == 200
        data = response2.get_json()
        assert data.get("ok") is True

    def test_telegram_rejects_bad_secret(self, client, app):
        """When a webhook secret is configured, bad tokens must return 403."""
        import twin.triggers.webhook_server as ws

        with patch.object(ws, "TELEGRAM_WEBHOOK_SECRET", "correct-secret"):
            with app.test_client() as c:
                response = c.post(
                    "/telegram",
                    json=_telegram_update(),
                    content_type="application/json",
                    headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
                )
        assert response.status_code == 403

    def test_telegram_accepts_correct_secret(self, client, app):
        """When a webhook secret is configured, correct tokens must pass through."""
        import twin.triggers.webhook_server as ws

        with (
            patch.object(ws, "TELEGRAM_WEBHOOK_SECRET", "correct-secret"),
            patch("twin.triggers.webhook_server.handle_update", new=AsyncMock(return_value={"status": "ok"})),
            patch("httpx.post"),
        ):
            with app.test_client() as c:
                response = c.post(
                    "/telegram",
                    json=_telegram_update(update_id=888),
                    content_type="application/json",
                    headers={"X-Telegram-Bot-Api-Secret-Token": "correct-secret"},
                )
        assert response.status_code == 200
