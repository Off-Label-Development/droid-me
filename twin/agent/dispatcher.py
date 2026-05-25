"""Model routing dispatcher.

Routes tasks to the cheapest sufficient model.
Keeps the Anthropic SDK behind a clean abstraction so the
agent loop and tools never import `anthropic` directly.
"""

import logging
import time
from enum import Enum
from typing import Optional

import anthropic

from twin.config.settings import (
    ANTHROPIC_API_KEY,
    MAX_TOKENS_DEFAULT,
    MODEL_HAIKU,
    MODEL_OPUS,
    MODEL_SONNET,
)

logger = logging.getLogger(__name__)


class ModelTier(Enum):
    HAIKU = MODEL_HAIKU
    SONNET = MODEL_SONNET
    OPUS = MODEL_OPUS


# ── Routing logic ───────────────────────────────────────────────

# Task types that route to Haiku (cheap, fast)
_HAIKU_TASKS = frozenset({
    "classify", "route", "extract_simple", "summarize_short",
})

# Task types that route to Opus (deep reasoning)
_OPUS_TASKS = frozenset({
    "architecture", "strategy", "debug_complex", "analysis_deep",
})


def route_task(
    task_type: str = "general",
    complexity: str = "normal",
) -> ModelTier:
    """Route to cheapest sufficient model.

    Args:
        task_type: Semantic label for the task.
        complexity: "normal" or "complex".

    Returns:
        ModelTier indicating which model to use.
    """
    if task_type in _HAIKU_TASKS:
        return ModelTier.HAIKU

    if task_type in _OPUS_TASKS or complexity == "complex":
        return ModelTier.OPUS

    return ModelTier.SONNET


def route_for_batch() -> ModelTier:
    """Scheduled batch jobs always use Sonnet via Batch API."""
    return ModelTier.SONNET


# ── Model client abstraction ────────────────────────────────────

class ModelClient:
    """Thin wrapper around the Anthropic SDK.

    All Claude API calls go through this class. When migrating
    to LangGraph, replace the internals here — agent logic and
    tools don't change.
    """

    # Seconds to skip the beta endpoint after an MCP failure.
    # Covers the full tool-loop within a turn while allowing recovery between turns.
    _MCP_BACKOFF_S: float = 120.0

    def __init__(self, api_key: Optional[str] = None):
        self._client = anthropic.Anthropic(
            api_key=api_key or ANTHROPIC_API_KEY,
        )
        self._mcp_failed_at: float = 0.0  # monotonic timestamp of last MCP failure; 0 = never

    @property
    def _mcp_in_backoff(self) -> bool:
        """True when MCP recently failed and the backoff window has not expired."""
        return self._mcp_failed_at > 0 and (time.monotonic() - self._mcp_failed_at) < self._MCP_BACKOFF_S

    def chat(
        self,
        messages: list[dict],
        system: str = "",
        model: Optional[ModelTier] = None,
        max_tokens: int = MAX_TOKENS_DEFAULT,
        tools: Optional[list[dict]] = None,
        mcp_servers: Optional[list[dict]] = None,
    ) -> anthropic.types.Message:
        """Send a message to Claude and return the full response.

        Args:
            messages: Conversation history in Anthropic format.
            system: System prompt string.
            model: ModelTier to use. Defaults to Sonnet.
            max_tokens: Maximum output tokens.
            tools: Tool definitions (Anthropic tool-use format).
            mcp_servers: MCP server definitions (Composio format). When set the
                beta MCP endpoint is used. If the Anthropic API cannot reach the
                MCP server the call is automatically retried without MCP so that
                local tools (Qdrant, Tavily, Filesystem) continue to work.
        Returns:
            Full Anthropic Message object.
        """
        kwargs: dict = {
            "model": (model or ModelTier.SONNET).value,
            "max_tokens": max_tokens,
            "messages": messages,
        }
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = tools
        if mcp_servers:
            if self._mcp_in_backoff:
                remaining = self._MCP_BACKOFF_S - (time.monotonic() - self._mcp_failed_at)
                logger.debug(
                    "MCP in backoff (%.0fs remaining) — skipping beta endpoint.",
                    remaining,
                )
                return self._client.messages.create(**kwargs)

            kwargs["mcp_servers"] = mcp_servers
            kwargs["extra_headers"] = {"anthropic-beta": "mcp-client-2025-04-04"}
            try:
                return self._client.beta.messages.create(**kwargs)
            except anthropic.BadRequestError as e:
                if _is_mcp_error(e):
                    self._mcp_failed_at = time.monotonic()
                    logger.warning(
                        "MCP server unreachable or returned an error (%s). "
                        "Falling back to non-MCP mode for %.0fs.",
                        _mcp_error_message(e),
                        self._MCP_BACKOFF_S,
                    )
                    kwargs.pop("mcp_servers")
                    kwargs.pop("extra_headers", None)
                    return self._client.messages.create(**kwargs)
                raise
        return self._client.messages.create(**kwargs)


# ── MCP error helpers ───────────────────────────────────────────

def _mcp_error_message(e: anthropic.BadRequestError) -> str:
    """Extract the human-readable message from an Anthropic BadRequestError."""
    body = getattr(e, "body", None)
    if isinstance(body, dict):
        return body.get("error", {}).get("message", str(e))
    return str(e)


def _is_mcp_error(e: anthropic.BadRequestError) -> bool:
    """Return True when the error is caused by MCP server communication failure.

    Detects the ``invalid_request_error`` with message
    ``'Error while communicating with MCP server.'`` that the Anthropic API
    returns when it cannot reach the configured MCP server URL.
    """
    return "mcp" in _mcp_error_message(e).lower()
