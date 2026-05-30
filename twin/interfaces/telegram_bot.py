"""
Telegram Bot — Webhook adapter routing messages to the twin agent.

Integrates with:
    - twin.agent.dispatcher.ModelClient for API calls
    - twin.agent.tool_registry.should_proceed() for trust gating
    - twin.agent.system_prompt.build_system_prompt() for context

Approval flow:
    When process_response hits an approval_required tool, it calls back
    to this module to send inline keyboard buttons. the user taps Approve/Reject.
    The callback resolves the pending approval and re-enters the tool loop.

This module is imported by webhook_server.py — not run directly.
"""

import os
import json
import asyncio
import logging
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Optional, Callable, Awaitable

import httpx

from twin.config.settings import TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_USER_ID
from twin.agent.session_stats import SESSION_STATS_PATH

logger = logging.getLogger("twin.telegram")

# ──────────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────────

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
MAX_MESSAGE_LENGTH = 4000  # Telegram limit is 4096; leave margin

# Parse allowed user ID (already loaded from .env via settings.py)
_ALLOWED_USER_ID = int(TELEGRAM_ALLOWED_USER_ID) if TELEGRAM_ALLOWED_USER_ID else 0


# ──────────────────────────────────────────────────
# PENDING APPROVALS
# ──────────────────────────────────────────────────
# In-memory store for tool calls awaiting the user's approval.
# Keyed by short ID. Process restart clears them (safe default).

@dataclass
class PendingApproval:
    tool_name: str
    tool_input: dict
    tool_use_id: str          # Anthropic tool_use block ID
    context: str              # What the tool will do (human-readable)
    messages_snapshot: list    # Conversation state at time of request
    system_prompt: str
    chat_id: int
    requested_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


_pending: dict[str, PendingApproval] = {}
_counter = 0


def create_pending(tool_name: str, tool_input: dict, tool_use_id: str,
                   context: str, messages: list, system_prompt: str,
                   chat_id: int) -> str:
    global _counter
    _counter += 1
    pid = f"ap_{_counter}"
    _pending[pid] = PendingApproval(
        tool_name=tool_name,
        tool_input=tool_input,
        tool_use_id=tool_use_id,
        context=context,
        messages_snapshot=[m.copy() if isinstance(m, dict) else m for m in messages],
        system_prompt=system_prompt,
        chat_id=chat_id,
    )
    return pid


def pop_pending(pid: str) -> Optional[PendingApproval]:
    return _pending.pop(pid, None)


# ──────────────────────────────────────────────────
# TELEGRAM API HELPERS
# ──────────────────────────────────────────────────

async def _post(endpoint: str, payload: dict) -> dict:
    """POST to Telegram Bot API."""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"{TELEGRAM_API}/{endpoint}", json=payload)
        return resp.json()


async def send_message(chat_id: int, text: str,
                       parse_mode: str = "Markdown",
                       reply_markup: Optional[dict] = None) -> dict:
    """Send a message, splitting if too long."""
    chunks = _split_message(text)
    result = {}
    for i, chunk in enumerate(chunks):
        payload: dict = {"chat_id": chat_id, "text": chunk, "parse_mode": parse_mode}
        if reply_markup and i == len(chunks) - 1:
            payload["reply_markup"] = reply_markup
        result = await _post("sendMessage", payload)
        # Retry without parse_mode if Markdown fails
        if not result.get("ok"):
            payload.pop("parse_mode", None)
            result = await _post("sendMessage", payload)
    return result


async def send_typing(chat_id: int) -> None:
    await _post("sendChatAction", {"chat_id": chat_id, "action": "typing"})


async def answer_callback(callback_query_id: str, text: str = "") -> dict:
    return await _post("answerCallbackQuery",
                       {"callback_query_id": callback_query_id, "text": text})


async def edit_message(chat_id: int, message_id: int, text: str) -> dict:
    return await _post("editMessageText", {
        "chat_id": chat_id, "message_id": message_id,
        "text": text, "parse_mode": "Markdown",
    })


async def send_approval_request(chat_id: int, approval_id: str,
                                 tool_name: str, context: str) -> dict:
    """Send inline Approve / Reject buttons."""
    text = (
        f"🔐 *Approval Required*\n\n"
        f"*Tool:* `{tool_name}`\n"
        f"*Action:* {context}\n\n"
        f"Approve or reject?"
    )
    markup = {
        "inline_keyboard": [[
            {"text": "✅ Approve", "callback_data": f"approve:{approval_id}"},
            {"text": "❌ Reject", "callback_data": f"reject:{approval_id}"},
        ]]
    }
    return await send_message(chat_id, text, reply_markup=markup)


async def send_notification(chat_id: int, tool_name: str) -> dict:
    """FYI notification for draft_notify tier tools."""
    return await send_message(chat_id, f"ℹ️ FYI: Twin used `{tool_name}`")


# ──────────────────────────────────────────────────
# WEBHOOK REGISTRATION
# ──────────────────────────────────────────────────

async def register_webhook(webhook_url: str, secret_token: str = "") -> dict:
    """
    Register the Telegram webhook.
    Call once on deploy or when Tailscale URL changes.

    Args:
        webhook_url: e.g. https://your-machine.tailnet.ts.net:8443/telegram
        secret_token: random string for header verification
    """
    payload: dict = {
        "url": webhook_url,
        "allowed_updates": ["message", "callback_query"],
    }
    if secret_token:
        payload["secret_token"] = secret_token
    result = await _post("setWebhook", payload)
    logger.info(f"Webhook registration: {result}")
    return result


async def get_webhook_info() -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(f"{TELEGRAM_API}/getWebhookInfo")
        return resp.json()


# ──────────────────────────────────────────────────
# CONTEXT REPORT HELPERS
# ──────────────────────────────────────────────────

def _format_context_window(context_window: int) -> str:
    """Format a context window token count as a compact human-readable string."""
    if context_window >= 1_000_000:
        return f"{context_window // 1_000_000}M"
    if context_window >= 1_000:
        return f"{context_window // 1_000}K"
    return str(context_window)


def _get_context_status(percent_used: float) -> str:
    """Return the status tier string for the given context usage percentage."""
    if percent_used >= 75:
        return "🛑 HARD STOP — archiving only"
    if percent_used >= 50:
        return "🔶 ESCALATE — finalize artifacts, wind down"
    if percent_used >= 25:
        return "⚠️ FLAG — consider wrapping up or starting fresh session"
    return "✅ Clean"


def format_context_report(stats: dict) -> str:
    """Format a session_stats.json payload as a human-readable context report.

    Args:
        stats: Dict parsed from ``session_stats.json``.

    Returns:
        Multi-line string matching the canonical /context output format.
    """
    input_tokens = stats.get("total_input_tokens", 0)
    output_tokens = stats.get("total_output_tokens", 0)
    total_tokens = input_tokens + output_tokens
    context_window = stats.get("context_window", 1_000_000)
    percent_used = stats.get("percent_used", 0.0)
    model = stats.get("model", "unknown")

    window_label = _format_context_window(context_window)
    status = _get_context_status(percent_used)
    status_with_context = f"{status} ({model}, {window_label} window)"

    return (
        f"Context usage:\n"
        f"  {'Input:':<8}{input_tokens:,} tokens\n"
        f"  {'Output:':<8}{output_tokens:,} tokens\n"
        f"  {'Total:':<8}{total_tokens:,} tokens ({percent_used:.1f}% of {window_label})\n"
        f"  {'Model:':<8}{model} ({window_label} window)\n"
        f"  {'Status:':<8}{status_with_context}"
    )


# ──────────────────────────────────────────────────
# INCOMING UPDATE HANDLER
# ──────────────────────────────────────────────────

async def handle_update(update: dict,
                        agent_fn: Optional[Callable[[str], Awaitable[str]]] = None,
                        admin_commands: Optional[dict[str, Callable]] = None,
                        ) -> dict:
    """
    Process an incoming Telegram update.

    Args:
        update: Raw Telegram update dict from webhook
        agent_fn: async callable(user_text) -> response_text
                  Wire this to twin.agent.main.handle_message()
        admin_commands: dict of command_name -> callable returning status dict
                  e.g. {"reload": reload_fn, "clear": clear_fn}

    Returns:
        Status dict for logging.
    """
    # ── Callback queries (approval buttons) ──
    if "callback_query" in update:
        return await _handle_callback(update["callback_query"])

    # ── Regular messages ──
    message = update.get("message", {})
    if not message:
        return {"status": "ignored", "reason": "no message"}

    user_id = message.get("from", {}).get("id", 0)
    chat_id = message.get("chat", {}).get("id", 0)
    text = message.get("text", "")

    # Security: allowlist check
    if user_id != _ALLOWED_USER_ID:
        logger.warning(f"Rejected message from user {user_id}")
        return {"status": "rejected", "reason": "unauthorized"}

    if not text:
        return {"status": "ignored", "reason": "no text"}

    logger.info(f"Message from the user: {text[:80]}...")

    # ── Special commands ──
    cmd = text.strip().lower()

    if cmd == "/start":
        await send_message(chat_id, "Twin online. 🟢")
        return {"status": "ok", "command": "start"}

    if cmd == "/status":
        pending_count = len(_pending)
        await send_message(
            chat_id,
            f"*Twin Status*\nPending approvals: {pending_count}\nAgent: connected",
        )
        return {"status": "ok", "command": "status"}

    if cmd == "/context":
        try:
            if SESSION_STATS_PATH.exists():
                stats_data = json.loads(SESSION_STATS_PATH.read_text(encoding="utf-8"))
                report = format_context_report(stats_data)
            else:
                report = "No session stats available yet."
        except Exception as e:
            logger.debug(f"Failed to read session_stats.json: {e}")
            report = "⚠️ Could not read context stats."
        await send_message(chat_id, report)
        return {"status": "ok", "command": "context"}

    if cmd == "/reload" and admin_commands and "reload" in admin_commands:
        result = admin_commands["reload"]()
        await send_message(
            chat_id,
            f"♻️ *Reloaded*\nSystem prompt: {result.get('system_prompt_chars', '?')} chars\nHistory cleared.",
        )
        return {"status": "ok", "command": "reload"}

    if cmd == "/clear" and admin_commands and "clear" in admin_commands:
        admin_commands["clear"]()
        await send_message(chat_id, "🧹 Conversation history cleared.")
        return {"status": "ok", "command": "clear"}

    if text.strip().lower().startswith("/model") and admin_commands and "model" in admin_commands:
        parts = text.strip().split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            await send_message(chat_id, "Usage: `/model haiku|sonnet|opus`")
            return {"status": "ok", "command": "model", "detail": "missing_arg"}
        model_name = parts[1].strip()
        result = admin_commands["model"](model_name)
        if "error" in result:
            await send_message(chat_id, f"❌ {result['error']}")
            return {"status": "error", "command": "model", "detail": result["error"]}
        await send_message(
            chat_id,
            f"🔄 *Model switched to {result['alias']}*\n`{result['model']}`\nContext reset.",
        )
        return {"status": "ok", "command": "model", "model": result["model"]}

    if cmd == "/help":
        await send_message(chat_id, (
            "*Commands:*\n"
            "/status — System info\n"
            "/context — Context window usage (zero token cost)\n"
            "/reload — Reload memory + clear history\n"
            "/clear — Clear conversation history\n"
            "/model haiku|sonnet|opus — Switch model + reset context\n"
            "/help — This message"
        ))
        return {"status": "ok", "command": "help"}

    # ── Route to agent ──
    if agent_fn is None:
        await send_message(chat_id, "⚠️ Agent not connected.")
        return {"status": "error", "reason": "no agent_fn"}

    try:
        await send_typing(chat_id)
        response_text = await agent_fn(text)
        if not response_text:
            response_text = "_(Processed but no response generated.)_"
        await send_message(chat_id, response_text)
        return {"status": "ok", "length": len(response_text)}
    except Exception as e:
        logger.exception(f"Agent error: {e}")
        await send_message(chat_id, f"⚠️ Error:\n```\n{str(e)[:500]}\n```")
        return {"status": "error", "reason": str(e)}


async def _handle_callback(callback_query: dict) -> dict:
    """Handle approval button presses."""
    user_id = callback_query.get("from", {}).get("id", 0)
    if user_id != _ALLOWED_USER_ID:
        return {"status": "rejected", "reason": "unauthorized"}

    data = callback_query.get("data", "")
    cb_id = callback_query.get("id", "")
    msg = callback_query.get("message", {})
    chat_id = msg.get("chat", {}).get("id", 0)
    message_id = msg.get("message_id", 0)

    if ":" not in data:
        await answer_callback(cb_id, "Invalid")
        return {"status": "error"}

    action, approval_id = data.split(":", 1)
    pending = pop_pending(approval_id)

    if not pending:
        await answer_callback(cb_id, "⏰ Expired")
        return {"status": "expired"}

    if action == "approve":
        await answer_callback(cb_id, "✅ Approved")
        await edit_message(
            chat_id, message_id,
            f"✅ *Approved:* `{pending.tool_name}`\n_{pending.context}_",
        )
        return {
            "status": "approved",
            "tool_name": pending.tool_name,
            "tool_input": pending.tool_input,
            "tool_use_id": pending.tool_use_id,
        }

    elif action == "reject":
        await answer_callback(cb_id, "❌ Rejected")
        await edit_message(
            chat_id, message_id,
            f"❌ *Rejected:* `{pending.tool_name}`\n_{pending.context}_",
        )
        return {"status": "rejected", "tool_name": pending.tool_name}

    return {"status": "unknown_action"}


# ──────────────────────────────────────────────────
# UTILITY
# ──────────────────────────────────────────────────

def _split_message(text: str) -> list[str]:
    """Split long messages at paragraph boundaries."""
    if len(text) <= MAX_MESSAGE_LENGTH:
        return [text]
    chunks = []
    while text:
        if len(text) <= MAX_MESSAGE_LENGTH:
            chunks.append(text)
            break
        split_at = text.rfind("\n\n", 0, MAX_MESSAGE_LENGTH)
        if split_at == -1:
            split_at = text.rfind("\n", 0, MAX_MESSAGE_LENGTH)
        if split_at == -1:
            split_at = text.rfind(" ", 0, MAX_MESSAGE_LENGTH)
        if split_at == -1:
            split_at = MAX_MESSAGE_LENGTH
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip()
    return chunks
