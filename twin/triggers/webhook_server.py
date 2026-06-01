"""
Webhook Server — Receives Telegram updates and routes to the twin agent.

Runs on port 8443. Tailscale Funnel exposes this publicly.

Routes:
    POST /telegram  — Telegram webhook (secret token verified)
    GET  /health    — Health check for uptime monitoring

Usage:
    python -m twin.triggers.webhook_server

Env vars required:
    TELEGRAM_BOT_TOKEN
    TELEGRAM_ALLOWED_USER_ID
    TELEGRAM_WEBHOOK_SECRET  (optional but recommended)
"""

import asyncio
import hmac
import logging
import os
import sys
from threading import Thread

from flask import Flask, request, abort, jsonify
import httpx

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from twin.interfaces.telegram_bot import handle_update, send_message, send_notification
from twin.agent.dispatcher import ModelClient, ModelTier
from twin.agent.system_prompt import build_system_prompt
from twin.agent.tool_registry import should_proceed, classify_tool
from twin.agent.tools_qdrant import QDRANT_TOOL_DEFINITIONS, qdrant_search, qdrant_upsert
from twin.agent.tools_tavily import TAVILY_TOOL_DEFINITIONS, tavily_search, tavily_extract
from twin.agent.tools_filesystem import FILESYSTEM_TOOL_DEFINITIONS, fs_read, fs_write, fs_list
from twin.agent.main import (
    ALL_TOOL_DEFINITIONS,
    TOOL_IMPLEMENTATIONS,
    execute_tool,
    build_mcp_servers,
)
from twin.agent.session_stats import SessionStats, init_session, accumulate, write_stats
from twin.agent.tool_tracer import traced_execute_tool
from twin.agent.context_snapshot import write_context_snapshot, generate_delta_report
from twin.agent.utils import format_user_message
from twin.config.settings import TELEGRAM_BOT_TOKEN, MEMORIES_DIR, LOGS_DIR, TELEGRAM_ALLOWED_USER_ID

# ── Logging setup ─────────────────────────────────────────────────────────────
# twin.* operational events  → twin/memories/logs/webhook.log  (in fs_read scope)
# werkzeug HTTP access logs  → twin/logs/webhook_access.log    (outside fs_read scope)
_op_log_dir = MEMORIES_DIR / "logs"
_op_log_dir.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

_formatter = logging.Formatter("%(asctime)s [%(name)s] %(message)s")

_op_handler = logging.FileHandler(_op_log_dir / "webhook.log")
_op_handler.setFormatter(_formatter)

_access_handler = logging.FileHandler(LOGS_DIR / "webhook_access.log")
_access_handler.setFormatter(_formatter)

# Root logger handles all twin.* and other app loggers
logging.root.setLevel(logging.INFO)
logging.root.addHandler(_op_handler)

# Werkzeug HTTP access log routed exclusively to the access log file
_werkzeug_logger = logging.getLogger("werkzeug")
_werkzeug_logger.setLevel(logging.INFO)
_werkzeug_logger.addHandler(_access_handler)
_werkzeug_logger.propagate = False

logger = logging.getLogger("twin.webhook")

WEBHOOK_PORT = int(os.getenv("WEBHOOK_PORT", "8443"))
TELEGRAM_WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")

# ──────────────────────────────────────────────────
# AGENT STATE (module-level singleton for the webhook process)
# ──────────────────────────────────────────────────

_client: ModelClient = None          # type: ignore
_system_prompt: str = ""
_mcp_servers: list = []
_messages: list[dict] = []           # Conversation history (persists within process)
_current_model: ModelTier = ModelTier.SONNET  # Active model tier (switchable via /model)
_session_stats: "SessionStats | None" = None  # Token usage tracker
_event_loop: asyncio.AbstractEventLoop = None  # type: ignore
_seen_update_ids: set[int] = set()   # Dedup Telegram retries by update_id

# Maps the short alias used in the /model command to a ModelTier
_MODEL_ALIASES: dict[str, ModelTier] = {
    "haiku": ModelTier.HAIKU,
    "sonnet": ModelTier.SONNET,
    "opus": ModelTier.OPUS,
}


def _init_agent():
    """Initialize the twin agent (called once on server start)."""
    global _client, _system_prompt, _mcp_servers, _session_stats
    _client = ModelClient()
    _system_prompt = build_system_prompt(include_memory=True)
    _mcp_servers = build_mcp_servers()
    _session_stats = init_session(_current_model)
    logger.info(f"Agent initialized | system prompt: {len(_system_prompt)} chars")
    logger.info(f"MCP servers: {len(_mcp_servers)} configured")
    logger.info(f"Tools: {[t['name'] for t in ALL_TOOL_DEFINITIONS]}")


# ──────────────────────────────────────────────────
# AGENT ENTRY POINT (called by Telegram handler)
# ──────────────────────────────────────────────────

import json

async def handle_message(user_text: str) -> str:
    """
    Process a message from Telegram through the twin agent.

    This mirrors the CLI loop in main.py but returns a string
    instead of printing. Shares the same tool dispatch and
    process_response logic.
    """
    global _messages, _session_stats

    _messages.append({"role": "user", "content": format_user_message(user_text)})

    # Collect threshold alerts across all API calls in this turn
    turn_alerts: list[str] = []

    # Write context snapshot before calling the model (Layer 1)
    turn_num = _session_stats.turns + 1
    snapshot = write_context_snapshot(
        turn=turn_num,
        messages=_messages,
        system_prompt=_system_prompt,
        model=_current_model.value,
        session_id=_session_stats.session_id,
    )

    try:
        response = _client.chat(
            messages=_messages,
            system=_system_prompt,
            model=_current_model,
            tools=ALL_TOOL_DEFINITIONS,
            mcp_servers=_mcp_servers,
        )
    except Exception as e:
        _messages.pop()  # Remove failed message
        raise

    # Accumulate usage from initial response
    turn_alerts.extend(accumulate(_session_stats, response, _current_model))

    # Process tool use cycles (mirrors main.py process_response)
    max_iterations = 10
    iteration = 0

    while response.stop_reason == "tool_use" and iteration < max_iterations:
        iteration += 1

        tool_results = []
        assistant_content = []

        for block in response.content:
            if block.type == "text":
                assistant_content.append({
                    "type": "text",
                    "text": block.text,
                })
            elif block.type == "tool_use":
                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })

                can_proceed, message = should_proceed(block.name)

                if can_proceed:
                    # autonomous or draft_notify
                    logger.info(f"Tool: {block.name}")
                    result = traced_execute_tool(
                        name=block.name,
                        args=block.input,
                        execute_fn=execute_tool,
                        session_stats=_session_stats,
                        session_id=_session_stats.session_id if _session_stats else None,
                        turn=turn_num,
                        tool_use_id=block.id,
                    )

                    # If draft_notify, send FYI to Telegram
                    if message and classify_tool(block.name) == "draft_notify":
                        # Fire and forget notification
                        try:
                            # Get chat_id from the last known good state
                            # (telegram_bot passes it via the closure)
                            pass  # Notification handled at higher level if needed
                        except Exception:
                            pass
                else:
                    if message is None:
                        # Blocked
                        result = f"Tool '{block.name}' is blocked by trust policy."
                        logger.warning(f"BLOCKED: {block.name}")
                    else:
                        # approval_required — deny for now in Telegram mode too.
                        # Phase 1b: wire approval flow with pending + callback.
                        result = (
                            f"Tool '{block.name}' requires the user's approval. "
                            f"Asking via Telegram..."
                        )
                        logger.info(f"APPROVAL NEEDED: {block.name}")
                        # TODO (Week 3 stretch): create_pending() + send_approval_request()
                        # For now, return the denial to Claude so it can inform the user.

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })

        _messages.append({"role": "assistant", "content": assistant_content})
        _messages.append({"role": "user", "content": tool_results})

        response = _client.chat(
            messages=_messages,
            system=_system_prompt,
            model=_current_model,
            tools=ALL_TOOL_DEFINITIONS,
            mcp_servers=_mcp_servers,
        )

        # Accumulate usage from tool follow-up response
        turn_alerts.extend(accumulate(_session_stats, response, _current_model))

    # Extract final text
    text_parts = [block.text for block in response.content if block.type == "text"]
    final_text = "\n".join(text_parts) if text_parts else "[No text response]"

    _messages.append({"role": "assistant", "content": final_text})

    # Increment turn counter and persist stats
    _session_stats.turns += 1
    # Update context_transparency from the snapshot taken before this turn
    _session_stats.context_transparency["interface_turns_visible"] = snapshot.get(
        "interface_turns_visible", 0
    )
    _session_stats.context_transparency["model_context_segments"] = snapshot.get(
        "segment_names", []
    )
    _session_stats.context_transparency[
        "estimated_tokens_not_visible_in_interface"
    ] = snapshot.get("non_interface_tokens", 0)
    write_stats(_session_stats, _current_model)

    # Write delta report after stats so both files are in sync (Layer 3)
    generate_delta_report(
        turn=turn_num,
        messages=_messages,
        system_prompt=_system_prompt,
        session_id=_session_stats.session_id,
    )

    # Log token usage
    if response.usage:
        logger.info(
            f"{response.model} | "
            f"in: {response.usage.input_tokens} | out: {response.usage.output_tokens} | "
            f"session total: {_session_stats.total_input_tokens + _session_stats.total_output_tokens:,} tokens "
            f"({_session_stats.turns} turns)"
        )

    # Send threshold alert notifications via Telegram
    if turn_alerts:
        _owner_id = int(TELEGRAM_ALLOWED_USER_ID) if TELEGRAM_ALLOWED_USER_ID else 0
        if _owner_id:
            for alert in turn_alerts:
                logger.warning(f"Context threshold: {alert}")
                try:
                    await send_message(_owner_id, alert)
                except Exception as e:
                    logger.debug(f"Failed to send threshold alert: {e}")

    return final_text


# ──────────────────────────────────────────────────
# FLASK APP
# ──────────────────────────────────────────────────

def create_app() -> Flask:
    app = Flask(__name__)

    @app.route("/health", methods=["GET"])
    def health():
        stats_summary = None
        if _session_stats is not None:
            from twin.agent.session_stats import CONTEXT_WINDOWS
            ctx = CONTEXT_WINDOWS.get(_current_model, 200_000)
            total = _session_stats.total_input_tokens + _session_stats.total_output_tokens
            stats_summary = {
                "session_id": _session_stats.session_id,
                "turns": _session_stats.turns,
                "total_tokens": total,
                "percent_used": round((total / ctx) * 100, 1) if ctx else 0,
            }
        return jsonify({
            "status": "ok",
            "agent": _client is not None,
            "model": _current_model.value if _client is not None else None,
            "history_length": len(_messages),
            "session_stats": stats_summary,
        })

    # ── Admin commands (accessible via Telegram /commands) ──
    def _do_reload() -> dict:
        global _system_prompt, _messages, _session_stats
        _system_prompt = build_system_prompt(include_memory=True)
        _messages.clear()
        _session_stats = init_session(_current_model)
        write_stats(_session_stats, _current_model)
        logger.info(f"Reloaded system prompt ({len(_system_prompt)} chars)")
        return {"system_prompt_chars": len(_system_prompt)}

    def _do_clear() -> dict:
        global _messages, _session_stats
        _messages.clear()
        _session_stats = init_session(_current_model)
        write_stats(_session_stats, _current_model)
        return {"status": "cleared"}

    def _do_model_switch(model_name: str) -> dict:
        """Switch the active model tier and reset conversation history.

        Args:
            model_name: One of 'haiku', 'sonnet', or 'opus' (case-insensitive).

        Returns:
            Dict with 'model' key on success, 'error' key on invalid name.
        """
        global _current_model, _messages, _session_stats
        alias = model_name.strip().lower()
        tier = _MODEL_ALIASES.get(alias)
        if tier is None:
            valid = ", ".join(_MODEL_ALIASES)
            return {"error": f"Unknown model '{model_name}'. Valid options: {valid}"}
        _current_model = tier
        _messages.clear()
        _session_stats = init_session(tier)
        write_stats(_session_stats, tier)
        logger.info(f"Model switched to {tier.value} | history cleared")
        return {"model": tier.value, "alias": alias}

    admin_commands = {
        "reload": _do_reload,
        "clear": _do_clear,
        "model": _do_model_switch,
    }

    @app.route("/telegram", methods=["POST"])
    def telegram_webhook():
        # Verify secret token if configured
        if TELEGRAM_WEBHOOK_SECRET:
            token = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
            if not hmac.compare_digest(token, TELEGRAM_WEBHOOK_SECRET):
                logger.warning("Invalid Telegram webhook secret")
                abort(403)

        update = request.get_json(force=True)
        update_id = update.get("update_id")

        # Dedup — Telegram retries the same update_id if we don't respond within 60s.
        # Drop silently; the original is already being processed.
        if update_id in _seen_update_ids:
            logger.info(f"Telegram update: {update_id} (duplicate — dropped)")
            return jsonify({"ok": True})
        _seen_update_ids.add(update_id)
        logger.info(f"Telegram update: {update_id}")

        # Immediate acknowledgment — before the background thread starts
        chat_id = update.get("message", {}).get("chat", {}).get("id")
        if chat_id:
            httpx.post(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                json={"chat_id": chat_id, "text": "Message received. Processing..."},
                timeout=5,
            )
             # TODO: This functionality should be moved to handle_message or other location in telegram_bot.py in a cleaner implementation

        # Fire and forget — return 200 immediately so Telegram doesn't retry.
        # handle_update sends the response via sendMessage when done.
        def _run():
            future = asyncio.run_coroutine_threadsafe(
                handle_update(update, agent_fn=handle_message, admin_commands=admin_commands),
                _event_loop,
            )
            try:
                result = future.result()  # No timeout — let the agent run as long as needed
                logger.info(f"Update {update_id} result: {result.get('status', '?')}")
            except Exception as e:
                logger.exception(f"Failed to process update {update_id}: {e}")
                # Notify Telegram so infrastructure failures surface proactively
                asyncio.run_coroutine_threadsafe(
                    send_message(chat_id, f"⚠️ Infrastructure error on update {update_id}:\n```\n{str(e)[:500]}\n```"),
                    _event_loop,
    )

        Thread(target=_run, daemon=True).start()
        return jsonify({"ok": True})

    @app.route("/clear", methods=["POST"])
    def clear_history():
        """Clear conversation history (useful for testing)."""
        result = _do_clear()
        return jsonify(result)

    @app.route("/reload", methods=["POST"])
    def reload_memory():
        """Reload working memory and rebuild system prompt.
        
        Use after memory files change (manual edits or twin fs_write).
        Also clears conversation history since the old context is stale.
        """
        result = _do_reload()
        return jsonify({"status": "reloaded", **result})

    return app


# ──────────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────────

def _start_event_loop(loop: asyncio.AbstractEventLoop):
    """Run the async event loop in a background thread."""
    asyncio.set_event_loop(loop)
    loop.run_forever()


def run_server():
    """Start the webhook server."""
    global _event_loop

    # Preflight
    if not TELEGRAM_BOT_TOKEN:
        print("ERROR: TELEGRAM_BOT_TOKEN not set in .env")
        sys.exit(1)

    # Start async event loop in background thread
    _event_loop = asyncio.new_event_loop()
    loop_thread = Thread(target=_start_event_loop, args=(_event_loop,), daemon=True)
    loop_thread.start()

    # Initialize agent — notify Telegram if startup fails so we don't have
    # a zombie server running with a broken agent and no indication of why.
    try:
        _init_agent()
    except Exception as e:
        logger.exception(f"Agent initialization failed: {e}")
        # No chat session exists yet at startup, so we send directly to the
        # owner's user ID which doubles as their chat ID in a private bot.
        asyncio.run_coroutine_threadsafe(
            send_message(
                int(TELEGRAM_ALLOWED_USER_ID),
                f"🚨 *Twin failed to start*\n```\n{str(e)[:500]}\n```",
            ),
            _event_loop,
        )
        sys.exit(1)

    # Create and run Flask app
    app = create_app()

    print(f"\n{'=' * 50}")
    print(f"  TWIN WEBHOOK SERVER")
    print(f"  Port: {WEBHOOK_PORT}")
    print(f"  Telegram secret: {'configured' if TELEGRAM_WEBHOOK_SECRET else 'NOT SET'}")
    print(f"{'=' * 50}\n")

    app.run(
        host="0.0.0.0",
        port=WEBHOOK_PORT,
        debug=False,  # No reloader in production
    )


if __name__ == "__main__":
    run_server()