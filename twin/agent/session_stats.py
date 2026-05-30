"""Session token usage tracker.

Accumulates input/output tokens across all API calls within a session,
writes a running summary to /twin/scratch/session_stats.json after each
turn, and emits alert messages when context window thresholds are crossed.

Usage (webhook_server.py / main.py):

    stats = init_session(ModelTier.SONNET)
    # after each client.chat() call:
    alerts = accumulate(stats, response, ModelTier.SONNET)
    # after the full turn (tool cycles complete):
    stats.turns += 1
    write_stats(stats, ModelTier.SONNET)
    # send alerts via Telegram / print to console as appropriate
"""

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Mapping

from twin.agent.dispatcher import ModelTier
from twin.config.settings import MODEL_PRICING, MODEL_PRICING_DEFAULT, SCRATCH_DIR


# ── Context window sizes per model tier (tokens) ───────────────
CONTEXT_WINDOWS: dict[ModelTier, int] = {
    ModelTier.HAIKU: 200_000,
    ModelTier.SONNET: 1_000_000,
    ModelTier.OPUS: 1_000_000,
}

# Per-threshold alert messages sent directly to the user via Telegram
ALERT_MESSAGES: Mapping[int, str] = MappingProxyType({
    25: "⚠️ Context at 25% — consider wrapping up or moving to a fresh session soon.",
    50: "🔶 Context at 50% — finalize artifacts and begin winding down.",
    75: "🛑 Context at 75% — archiving and finalization only. No new substantive work.",
})

# Warn at these context-window fill percentages (derived from ALERT_MESSAGES)
ALERT_THRESHOLDS: tuple[int, ...] = tuple(sorted(ALERT_MESSAGES))

# Destination file
SESSION_STATS_PATH = SCRATCH_DIR / "session_stats.json"


@dataclass
class SessionStats:
    """Running token usage and tool call metrics for one agent session."""

    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    model: str = ""
    model_tier: ModelTier = ModelTier.SONNET
    started_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    turns: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    # Per-session tool call summary (populated by tool_tracer.traced_execute_tool)
    tool_calls: dict = field(default_factory=lambda: {
        "total": 0,
        "by_tool": {},
        "failures": [],
        "last_called": "",
    })
    # Intended vs. executed tool call reconciliation (populated by tool_tracer)
    tool_reconciliation: dict = field(default_factory=lambda: {
        "intended": 0,
        "executed": 0,
        "failed": 0,
        "truncated": 0,
        "mismatches": [],
    })
    # Interface vs. model context transparency (populated by context_snapshot)
    context_transparency: dict = field(default_factory=lambda: {
        "interface_turns_visible": 0,
        "model_context_segments": [],
        "estimated_tokens_not_visible_in_interface": 0,
    })
    # Input tokens from the most recent API call (used for context window % calculation)
    last_input_tokens: int = 0
    # Thresholds already notified this session (avoids repeat alerts)
    _alerted_thresholds: set = field(default_factory=set, repr=False)


def init_session(model_tier: ModelTier) -> SessionStats:
    """Create a fresh SessionStats for a new session.

    Args:
        model_tier: The active model tier at session start.

    Returns:
        Initialized SessionStats instance.
    """
    return SessionStats(
        model=model_tier.value,
        model_tier=model_tier,
    )


def accumulate(
    stats: SessionStats,
    response: Any,
    model_tier: ModelTier,
) -> list[str]:
    """Add token counts from an API response and check alert thresholds.

    Call this after every ``client.chat()`` call, including tool-use
    follow-up calls within the same turn.

    Args:
        stats: The SessionStats to update in-place.
        response: Anthropic Message object (must have a ``usage`` attribute).
        model_tier: Model tier used for this call.

    Returns:
        List of human-readable alert strings for newly crossed thresholds.
        Empty list if no new threshold was crossed.
    """
    usage = getattr(response, "usage", None)
    if usage is None:
        return []

    input_tokens = getattr(usage, "input_tokens", 0)
    output_tokens = getattr(usage, "output_tokens", 0)
    stats.total_input_tokens += input_tokens
    stats.total_output_tokens += output_tokens
    stats.last_input_tokens = input_tokens

    # Accumulate cost using the model tier for this specific call so that
    # mid-session model switches are priced correctly.
    costs = MODEL_PRICING.get(model_tier.value, MODEL_PRICING_DEFAULT)
    stats.total_cost_usd += (
        (input_tokens / 1_000_000) * costs["input"]
        + (output_tokens / 1_000_000) * costs["output"]
    )

    # percent_used reflects cumulative session token usage relative to the context
    # window — this grows naturally as the session progresses and triggers alerts at
    # meaningful milestones even when individual call sizes stay small.
    context_window = CONTEXT_WINDOWS.get(model_tier, CONTEXT_WINDOWS[ModelTier.SONNET])
    total = stats.total_input_tokens + stats.total_output_tokens
    percent_used = (total / context_window) * 100 if context_window else 0.0

    alerts: list[str] = []
    for threshold in ALERT_THRESHOLDS:
        if percent_used >= threshold and threshold not in stats._alerted_thresholds:
            stats._alerted_thresholds.add(threshold)
            alerts.append(ALERT_MESSAGES.get(threshold, f"⚠️ Context at {threshold}%"))

    return alerts


def write_stats(stats: SessionStats, model_tier: ModelTier) -> None:
    """Serialize the current SessionStats to ``/twin/scratch/session_stats.json``.

    Non-fatal: any I/O error is silently swallowed so a broken filesystem
    never brings down the agent.

    Args:
        stats: The current session statistics.
        model_tier: Active model tier (used to look up context window + costs).
    """
    context_window = CONTEXT_WINDOWS.get(model_tier, CONTEXT_WINDOWS[ModelTier.SONNET])
    total_tokens = stats.total_input_tokens + stats.total_output_tokens
    percent_used = (total_tokens / context_window) * 100 if context_window else 0.0

    payload: dict = {
        "session_id": stats.session_id,
        "model": stats.model,
        "started_at": stats.started_at,
        "turns": stats.turns,
        "total_input_tokens": stats.total_input_tokens,
        "total_output_tokens": stats.total_output_tokens,
        "context_window": context_window,
        "percent_used": round(percent_used, 1),
        "total_cost_usd": round(stats.total_cost_usd, 6),
        "tool_calls": stats.tool_calls,
        "tool_reconciliation": stats.tool_reconciliation,
        "context_transparency": stats.context_transparency,
    }

    try:
        SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
        SESSION_STATS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    except Exception as e:
        logging.getLogger(__name__).debug(f"Failed to write session_stats.json: {e}")
