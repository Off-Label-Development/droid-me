"""Context snapshot logging and interface/model delta reporting.

Layer 1 — Context Snapshot Logging
    After constructing the messages array, serialize and write a snapshot
    to /twin/scratch/context_snapshot_{turn}.json recording exactly what
    was sent to the model: turn number, token count per segment, total
    tokens, model identifier, and timestamp.

Layer 3 — Interface vs. Model Delta Report
    On demand (or after each turn), generate a diff comparing what the
    interface (Telegram/CLI) shows versus what was actually in the model's
    context window. Written to /twin/scratch/delta_report_{session_id}.json
    for inspection via fs_read.

The two functions are non-fatal: any I/O or serialisation error is logged
at DEBUG level and silently swallowed so a broken filesystem never brings
down the agent.
"""

import json
import logging
from datetime import datetime, timezone

from twin.config.settings import SCRATCH_DIR

logger = logging.getLogger(__name__)

# Rough heuristic: ~4 chars per token (no external tokeniser needed).
_CHARS_PER_TOKEN = 4

# Memory section header written by memory_loader.format_memory_context().
_MEMORY_MARKER = "## Working Memory"


def _estimate_tokens(text: str) -> int:
    """Estimate token count from character length.

    Args:
        text: Any string (prompt segment, message content, …).

    Returns:
        Rough token count (minimum 1).
    """
    return max(1, len(text) // _CHARS_PER_TOKEN)


def write_context_snapshot(
    turn: int,
    messages: list[dict],
    system_prompt: str,
    model: str,
    session_id: str,
) -> dict:
    """Write a per-turn context snapshot to scratch and return the data.

    Serialises the full context sent to the model — system prompt (split
    into identity and memory segments when present), conversation history,
    and tool results — to ``/twin/scratch/context_snapshot_{turn}.json``.

    Args:
        turn: 1-indexed turn number for this conversation.
        messages: Full messages list as sent to the Anthropic API.
        system_prompt: System prompt string (may include working memory).
        model: Model identifier string (e.g. ``"claude-sonnet-4-6"``).
        session_id: Current session identifier for cross-reference.

    Returns:
        The snapshot dict (same object written to disk).  Callers can use
        the ``interface_turns_visible``, ``segment_names``, and
        ``non_interface_tokens`` keys to populate ``context_transparency``.
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    segments: list[dict] = []
    non_interface_tokens = 0

    # ── Split system prompt into identity + memory (when present) ──
    if _MEMORY_MARKER in system_prompt:
        idx = system_prompt.index(_MEMORY_MARKER)
        identity_text = system_prompt[:idx]
        memory_text = system_prompt[idx:]
        identity_tokens = _estimate_tokens(identity_text)
        memory_tokens = _estimate_tokens(memory_text)
        segments.append({
            "name": "system_prompt_identity",
            "tokens": identity_tokens,
            "chars": len(identity_text),
        })
        segments.append({
            "name": "memory_files",
            "tokens": memory_tokens,
            "chars": len(memory_text),
        })
        non_interface_tokens += identity_tokens + memory_tokens
    else:
        sp_tokens = _estimate_tokens(system_prompt)
        segments.append({
            "name": "system_prompt",
            "tokens": sp_tokens,
            "chars": len(system_prompt),
        })
        non_interface_tokens += sp_tokens

    # ── Walk messages and categorise by role / content type ────────
    history_tokens = 0
    tool_result_tokens = 0
    interface_turns_visible = 0

    for msg in messages:
        role = msg.get("role", "")
        content = msg.get("content", "")
        content_str = (
            json.dumps(content, default=str)
            if not isinstance(content, str)
            else content
        )
        msg_tokens = _estimate_tokens(content_str)

        if role == "user":
            if isinstance(content, list) and any(
                isinstance(c, dict) and c.get("type") == "tool_result"
                for c in content
            ):
                tool_result_tokens += msg_tokens
            else:
                interface_turns_visible += 1
                history_tokens += msg_tokens
        elif role == "assistant":
            history_tokens += msg_tokens

    if history_tokens > 0 or interface_turns_visible > 0:
        segments.append({
            "name": "conversation_history",
            "tokens": history_tokens,
            "interface_turns": interface_turns_visible,
            "total_messages": len(messages),
        })

    if tool_result_tokens > 0:
        segments.append({
            "name": "tool_results",
            "tokens": tool_result_tokens,
        })
        non_interface_tokens += tool_result_tokens

    total_tokens = sum(s.get("tokens", 0) for s in segments)
    segment_names = [s["name"] for s in segments]

    snapshot = {
        "turn": turn,
        "session_id": session_id,
        "timestamp": timestamp,
        "model": model,
        "segments": segments,
        "segment_names": segment_names,
        "total_estimated_tokens": total_tokens,
        "interface_turns_visible": interface_turns_visible,
        "non_interface_tokens": non_interface_tokens,
        "message_count": len(messages),
    }

    try:
        SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
        path = SCRATCH_DIR / f"context_snapshot_{turn}.json"
        path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        logger.debug("Context snapshot written: %s", path.name)
    except Exception as exc:
        logger.debug("Failed to write context snapshot: %s", exc)

    return snapshot


def generate_delta_report(
    turn: int,
    messages: list[dict],
    system_prompt: str,
    session_id: str,
) -> None:
    """Generate and write an interface/model delta report.

    Compares what an interface (Telegram, Claude.ai) would display against
    what the model actually received.  Highlights injected system context,
    memory file contents, and tool results not shown in the UI.

    The report is written to ``/twin/scratch/delta_report_{session_id}.json``
    and can be retrieved at any time via ``fs_read``.

    Args:
        turn: Current turn number (1-indexed).
        messages: Full messages list sent to the Anthropic API.
        system_prompt: System prompt string as sent to the API.
        session_id: Current session identifier.
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    interface_visible: list[dict] = []
    hidden_from_interface: list[dict] = []

    # System prompt is always hidden from the user-facing interface
    hidden_from_interface.append({
        "type": "system_prompt",
        "chars": len(system_prompt),
        "estimated_tokens": _estimate_tokens(system_prompt),
        "preview": (
            system_prompt[:200] + "…"
            if len(system_prompt) > 200
            else system_prompt
        ),
    })

    for i, msg in enumerate(messages):
        role = msg.get("role", "")
        content = msg.get("content", "")

        if isinstance(content, list) and any(
            isinstance(c, dict) and c.get("type") == "tool_result"
            for c in content
        ):
            # Tool result messages: sent to model, not shown in UI
            results_preview = [
                {
                    "tool_use_id": c.get("tool_use_id", ""),
                    "content_preview": str(c.get("content", ""))[:200],
                }
                for c in content
                if isinstance(c, dict) and c.get("type") == "tool_result"
            ]
            hidden_from_interface.append({
                "type": "tool_results",
                "message_index": i,
                "count": len(results_preview),
                "estimated_tokens": _estimate_tokens(
                    json.dumps(content, default=str)
                ),
                "results": results_preview,
            })

        elif isinstance(content, list) and any(
            isinstance(c, dict) and c.get("type") == "tool_use"
            for c in content
        ):
            # Tool-use blocks in assistant turn — visible but partial
            tool_calls = [
                {
                    "id": c.get("id", ""),
                    "name": c.get("name", ""),
                    "input_preview": str(c.get("input", ""))[:200],
                }
                for c in content
                if isinstance(c, dict) and c.get("type") == "tool_use"
            ]
            interface_visible.append({
                "role": role,
                "message_index": i,
                "visible": True,
                "note": "Tool call intentions (may not be shown in all interfaces)",
                "tool_calls": tool_calls,
            })

        else:
            content_str = str(content)
            interface_visible.append({
                "role": role,
                "message_index": i,
                "visible": True,
                "preview": (
                    content_str[:200] + "…"
                    if len(content_str) > 200
                    else content_str
                ),
            })

    report = {
        "session_id": session_id,
        "turn": turn,
        "timestamp": timestamp,
        "interface_visible": interface_visible,
        "hidden_from_interface": hidden_from_interface,
        "summary": {
            "visible_messages": len(interface_visible),
            "hidden_segments": len(hidden_from_interface),
            "total_hidden_tokens": sum(
                h.get("estimated_tokens", 0) for h in hidden_from_interface
            ),
        },
    }

    try:
        SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
        path = SCRATCH_DIR / f"delta_report_{session_id}.json"
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        logger.debug("Delta report written: %s", path.name)
    except Exception as exc:
        logger.debug("Failed to write delta report: %s", exc)
