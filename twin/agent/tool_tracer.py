"""LangSmith tool call tracing and per-session call statistics.

Wraps every ``execute_tool()`` invocation to:
  - Record per-call metrics (name, latency, success/failure)
  - Optionally send traces to LangSmith when ``LANGSMITH_API_KEY`` is set
  - Accumulate stats into ``SessionStats.tool_calls`` for session_stats.json
  - Track intended vs. executed reconciliation in
    ``SessionStats.tool_reconciliation`` (intended incremented before
    execution, executed/failed incremented after)

The module degrades gracefully when LangSmith is not configured — all
local stats still accumulate regardless.

Usage::

    result = traced_execute_tool(
        name=block.name,
        args=block.input,
        execute_fn=execute_tool,
        session_stats=session_stats,
        session_id=session_stats.session_id,
        turn=turn_number,
        tool_use_id=block.id,
    )
"""

import logging
import time
from datetime import datetime, timezone
from typing import Any, Callable

from twin.config.settings import LANGSMITH_API_KEY, LANGSMITH_PROJECT

logger = logging.getLogger(__name__)

# Results longer than this threshold are flagged as potentially truncated in
# tool_reconciliation.mismatches (the model may not have seen the full output).
RESULT_TRUNCATION_THRESHOLD = 10_000  # chars

# ── LangSmith client (optional) ────────────────────────────────

_LANGSMITH_AVAILABLE = False
_ls_client: Any = None
_RunTree: Any = None

if LANGSMITH_API_KEY:
    try:
        from langsmith import Client as _LangSmithClient
        from langsmith.run_trees import RunTree as _RunTreeCls

        _ls_client = _LangSmithClient(api_key=LANGSMITH_API_KEY)
        _RunTree = _RunTreeCls
        _LANGSMITH_AVAILABLE = True
        logger.info("LangSmith tracing enabled (project: %s)", LANGSMITH_PROJECT)
    except ImportError:
        logger.info("langsmith package not installed — LangSmith tracing disabled")
    except Exception as exc:
        logger.warning("LangSmith initialisation failed: %s", exc)


# ── Helpers ────────────────────────────────────────────────────

_SENSITIVE_KEYS = frozenset({"api_key", "token", "secret", "password", "key"})


def _sanitize_args(args: dict) -> dict:
    """Strip known-sensitive keys from tool arguments before logging.

    Args:
        args: Raw tool argument dict.

    Returns:
        Copy of *args* with sensitive values replaced by ``"***"``.
    """
    return {
        k: "***" if k.lower() in _SENSITIVE_KEYS else v
        for k, v in args.items()
    }


# ── Core tracer ────────────────────────────────────────────────

def traced_execute_tool(
    name: str,
    args: dict,
    execute_fn: Callable[[str, dict], str],
    session_stats: Any | None = None,
    session_id: str | None = None,
    turn: int | None = None,
    tool_use_id: str | None = None,
) -> str:
    """Execute a tool with timing, outcome recording, and optional LangSmith tracing.

    This is a drop-in replacement for direct ``execute_tool(name, args)`` calls.
    All local stats accumulation happens regardless of LangSmith configuration.

    The function increments ``session_stats.tool_reconciliation["intended"]``
    *before* execution and ``executed`` / ``failed`` *after* execution so that
    the reconciliation counters reflect reality even when execution crashes.
    Results longer than ``RESULT_TRUNCATION_THRESHOLD`` chars are flagged in
    ``tool_reconciliation.mismatches`` as potentially truncated.

    Args:
        name: Tool name.
        args: Tool arguments as a dict.
        execute_fn: The underlying ``execute_tool`` callable.
        session_stats: ``SessionStats`` instance whose ``tool_calls`` and
            ``tool_reconciliation`` dicts will be updated in-place.
            Pass ``None`` to skip local stat recording.
        session_id: Session identifier used as a LangSmith trace tag for
            grouping all tool calls within the same conversation.
        turn: Current conversation turn number (used in mismatch records).
        tool_use_id: The ``tool_use`` block ``id`` from the model response,
            used to correlate the model's intention with the execution in
            LangSmith traces.

    Returns:
        String result from the tool (same as calling ``execute_fn`` directly).
    """
    start = time.monotonic()
    timestamp = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
    sanitized = _sanitize_args(args)
    success = True
    result = ""
    error_msg: str | None = None

    # ── Log intention (before execution) ───────────────────────
    # Increment intended counter now so it reflects reality even if
    # execution crashes before we reach the post-execution block.
    if session_stats is not None and hasattr(session_stats, "tool_reconciliation"):
        session_stats.tool_reconciliation["intended"] += 1
    logger.debug("Tool intention: %s | args: %s | turn=%s", name, sanitized, turn)

    # ── Start LangSmith run ─────────────────────────────────────
    run: Any = None
    if _LANGSMITH_AVAILABLE and _RunTree is not None:
        try:
            tags = [f"session:{session_id}"] if session_id else []
            if tool_use_id:
                tags.append(f"tool_use_id:{tool_use_id}")
            run = _RunTree(
                name=name,
                run_type="tool",
                inputs={
                    "args": sanitized,
                    "tool_use_id": tool_use_id,
                    "turn": turn,
                },
                project_name=LANGSMITH_PROJECT,
                tags=tags,
            )
            run.post()
        except Exception as exc:
            logger.debug("LangSmith run start failed: %s", exc)
            run = None

    # ── Execute the tool ────────────────────────────────────────
    try:
        result = execute_fn(name, args)
        # execute_tool never raises; it returns "Error …" strings on failure
        if isinstance(result, str) and result.startswith("Error"):
            success = False
            error_msg = result
    except Exception as exc:
        success = False
        error_msg = str(exc)
        result = f"Error executing {name}: {exc}"

    # ── Finish ──────────────────────────────────────────────────
    latency_ms = round((time.monotonic() - start) * 1000, 1)
    result_len = len(result)
    is_truncated = result_len > RESULT_TRUNCATION_THRESHOLD

    # End the LangSmith run
    if run is not None:
        try:
            run.end(
                outputs={
                    "result": result[:500],  # Truncate large results
                    "result_length": result_len,
                    "truncated": is_truncated,
                },
                error=error_msg,
            )
            run.patch()
        except Exception as exc:
            logger.debug("LangSmith run end failed: %s", exc)

    # ── Accumulate into tool_calls (existing) ───────────────────
    if session_stats is not None and hasattr(session_stats, "tool_calls"):
        tc = session_stats.tool_calls
        tc["total"] += 1
        tc["by_tool"][name] = tc["by_tool"].get(name, 0) + 1
        tc["last_called"] = f"{name} @ {timestamp}"
        if not success and error_msg:
            tc["failures"].append({
                "tool": name,
                "error": error_msg,
                "timestamp": timestamp,
                "latency_ms": latency_ms,
            })

    # ── Accumulate into tool_reconciliation (new) ───────────────
    if session_stats is not None and hasattr(session_stats, "tool_reconciliation"):
        tr = session_stats.tool_reconciliation
        if success:
            tr["executed"] += 1
        else:
            tr["failed"] += 1
        if is_truncated:
            tr["truncated"] += 1
            tr["mismatches"].append({
                "tool": name,
                "turn": turn,
                "issue": (
                    f"result length {result_len:,} chars exceeds "
                    f"{RESULT_TRUNCATION_THRESHOLD:,}-char threshold"
                ),
            })
        elif not success:
            tr["mismatches"].append({
                "tool": name,
                "turn": turn,
                "issue": error_msg or "execution failed",
            })

    logger.debug(
        "Tool %s | %s | %.1fms%s",
        name,
        "OK" if success else "FAIL",
        latency_ms,
        f" | {error_msg}" if error_msg else "",
    )

    return result
