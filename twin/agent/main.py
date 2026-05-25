"""Twin agent — main entry point.

CLI conversation loop that loads working memory, routes to the
right model, and handles tool use (Qdrant memory, Tavily web search).

The agent loop lives in one function (run_conversation) so it can
be replaced by LangGraph later without touching tools or memory.
"""

import json
import sys
from typing import Any

from twin.agent.dispatcher import ModelClient, ModelTier
from twin.agent.system_prompt import build_system_prompt
from twin.agent.tool_registry import should_proceed
from twin.agent.tools_qdrant import (
    QDRANT_TOOL_DEFINITIONS,
    qdrant_search,
    qdrant_upsert,
)
from twin.agent.tools_tavily import (
    TAVILY_TOOL_DEFINITIONS,
    tavily_search,
    tavily_extract,
)
from twin.agent.tools_filesystem import (
    FILESYSTEM_TOOL_DEFINITIONS,
    fs_read,
    fs_write,
    fs_list,
)
from twin.agent.utils import format_user_message
from twin.agent.session_stats import SessionStats, init_session, accumulate, write_stats
from twin.agent.tool_tracer import traced_execute_tool
from twin.agent.context_snapshot import write_context_snapshot, generate_delta_report
from twin.config.settings import ANTHROPIC_API_KEY, COMPOSIO_API_KEY, COMPOSIO_MCP_URL


# ── Tool dispatch ───────────────────────────────────────────────

# Map tool names to their implementations.
# Add new tools here as they're built (Tavily, Filesystem, etc.)
TOOL_IMPLEMENTATIONS: dict[str, Any] = {
    "qdrant_search": qdrant_search,
    "qdrant_upsert": qdrant_upsert,
    "tavily_search": tavily_search,
    "tavily_extract": tavily_extract,
    "fs_read": fs_read,
    "fs_write": fs_write,
    "fs_list": fs_list,
}

# All tool definitions passed to Claude.
# Extend this list as tools are added.
ALL_TOOL_DEFINITIONS: list[dict] = [
    *QDRANT_TOOL_DEFINITIONS,
    *TAVILY_TOOL_DEFINITIONS,
    *FILESYSTEM_TOOL_DEFINITIONS,
]


def execute_tool(name: str, args: dict) -> str:
    """Execute a tool by name with given arguments.

    This is the generic tool interface. All tools are plain
    functions with typed inputs/outputs. When migrating to
    LangGraph, this becomes a tool node.

    Args:
        name: Tool name (must be in TOOL_IMPLEMENTATIONS).
        args: Tool arguments as a dict.

    Returns:
        String result to feed back to Claude.
    """
    func = TOOL_IMPLEMENTATIONS.get(name)
    if func is None:
        return f"Error: Unknown tool '{name}'"

    try:
        return func(**args)
    except Exception as e:
        return f"Error executing {name}: {e}"


# ── Agent loop ──────────────────────────────────────────────────

def process_response(
    client: ModelClient,
    response: Any,
    messages: list[dict],
    system_prompt: str,
    tools: list[dict],
    mcp_servers: list[dict],
    session_stats: SessionStats | None = None,
    model_tier: ModelTier | None = None,
    turn: int = 0,
) -> tuple[str, Any, list[str]]:
    """Process a Claude response, handling tool use cycles.

    If Claude returns tool_use blocks, execute them and feed
    results back. Repeat until Claude returns a text response.

    Args:
        client: The ModelClient instance.
        response: Initial Claude response.
        messages: Conversation history (mutated in place).
        system_prompt: System prompt for follow-up calls.
        tools: Tool definitions.
        mcp_servers: MCP server definitions.
        session_stats: Optional SessionStats to accumulate intermediate
            API call usage into. The caller is responsible for accumulating
            the initial response before calling this function.
        model_tier: Model tier for token cost/context-window lookup.
        turn: Current conversation turn number (passed to traced_execute_tool
            for reconciliation records).
    Returns:
        Tuple of (final text response, final response object, threshold alerts).
    """
    max_iterations = 10  # Safety valve
    iteration = 0
    tool_alerts: list[str] = []

    while response.stop_reason == "tool_use" and iteration < max_iterations:
        iteration += 1

        # Collect all tool calls from this response
        tool_results = []
        assistant_content = []

        for block in response.content:
            # Append text blocks without further processing
            if block.type == "text":
                assistant_content.append({
                    "type": "text",
                    "text": block.text,
                })
            # Process regular tool_use blocks (custom tools)
            elif block.type == "tool_use":
                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })

                # Check trust level
                can_proceed, message = should_proceed(block.name)
                if can_proceed:
                    if message:
                        print(f"  [{message}]")
                    print(f"  [Tool: {block.name}({json.dumps(block.input, default=str)[:100]}...)]")
                    result = traced_execute_tool(
                        name=block.name,
                        args=block.input,
                        execute_fn=execute_tool,
                        session_stats=session_stats,
                        session_id=session_stats.session_id if session_stats else None,
                        turn=turn,
                        tool_use_id=block.id,
                    )
                else:
                    if message is None:
                        # Blocked tool
                        result = f"Tool '{block.name}' is blocked by trust policy."
                        print(f"  [BLOCKED: {block.name}]")
                    else:
                        # Approval required — for now, auto-deny in CLI mode.
                        # Week 3: route approval to Telegram.
                        result = (
                            f"Tool '{block.name}' requires approval. "
                            "Approval flow not yet implemented (Week 3)."
                        )
                        print(f"  [APPROVAL NEEDED: {block.name}]")

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })

        # Add assistant response and tool results to history
        messages.append({"role": "assistant", "content": assistant_content})
        messages.append({"role": "user", "content": tool_results})

        # Call Claude again with tool results
        response = client.chat(
            messages=messages,
            system=system_prompt,
            model=model_tier or ModelTier.SONNET,
            tools=tools,
            mcp_servers=mcp_servers,
        )

        # Accumulate token usage from intermediate + final API responses
        if session_stats is not None and model_tier is not None:
            tool_alerts.extend(accumulate(session_stats, response, model_tier))

    # Extract final text
    text_parts = []
    for block in response.content:
        if block.type == "text":
            text_parts.append(block.text)

    final_text = "\n".join(text_parts) if text_parts else "[No text response]"

    # Add final assistant message to history
    messages.append({"role": "assistant", "content": final_text})

    return final_text, response, tool_alerts

def build_mcp_servers() -> list[dict]:
    if not COMPOSIO_MCP_URL or not COMPOSIO_API_KEY:
        return []
    return [{
        "type": "url",
        "url": COMPOSIO_MCP_URL,
        "name": "composio",
        "authorization_token": COMPOSIO_API_KEY,
        "tool_configuration": {
            "allowed_tools": [
                # EXECUTION ENGINE
                "COMPOSIO_MULTI_EXECUTE_TOOL",
                # READ-ONLY GitHub
                "GITHUB_LIST_PULL_REQUESTS",
                "GITHUB_GET_FILE_CONTENT",
                "GITHUB_LIST_REPOSITORIES",
                "GITHUB_GET_AN_ISSUE",
                # READ-ONLY Gmail
                "GMAIL_FETCH_EMAILS",
                "GMAIL_SEARCH_EMAILS",
                # READ-ONLY Drive
                "GOOGLEDRIVE_LIST_FILES",
                "GOOGLEDRIVE_GET_FILE_INFO",
                # READ-ONLY Calendar
                "GOOGLECALENDAR_LIST_EVENTS",
                "GOOGLECALENDAR_GET_EVENT",
                # Discovery tools (safe)
                "COMPOSIO_GET_TOOL_SCHEMAS",
                "COMPOSIO_SEARCH_TOOLS",
            ]
        }
    }]

def run_conversation() -> None:
    """Main conversation loop.

    Loads working memory once at start, then loops:
      user input → route model → call API (with tools) → handle
      tool calls → print response → repeat
    """
    # ── Preflight checks ────────────────────────────────────────
    if not ANTHROPIC_API_KEY:
        print(
            "ERROR: ANTHROPIC_API_KEY not set. "
            "Copy .env.example to .env and add your key."
        )
        sys.exit(1)

    # ── Initiate model client and build MCP server list ─────────
    client = ModelClient()
    mcp_servers = build_mcp_servers()
    if mcp_servers:
        print(f"Composio MCP: connected ({COMPOSIO_MCP_URL[:50]}...)")
    else:
        print("Composio MCP: not configured (set COMPOSIO_MCP_URL in .env)")

    # ── Load context once at start ──────────────────────────────
    print("Loading working memory...")
    system_prompt = build_system_prompt(include_memory=True)
    print(f"System prompt loaded ({len(system_prompt)} chars)")
    print(f"Tools available: {[t['name'] for t in ALL_TOOL_DEFINITIONS]}")

    # ── Conversation state ──────────────────────────────────────
    messages: list[dict] = []
    session_stats = init_session(ModelTier.SONNET)

    print("\n" + "=" * 60)
    print("  TWIN AGENT — CLI Mode")
    print("  Commands: quit, exit, clear, reload")
    print("=" * 60 + "\n")

    while True:
        # ── Get user input ──────────────────────────────────────
        try:
            user_input = input("the user > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit"):
            print("Goodbye.")
            break
        if user_input.lower() == "clear":
            messages.clear()
            session_stats = init_session(ModelTier.SONNET)
            print("[Context cleared]")
            continue
        if user_input.lower() == "reload":
            system_prompt = build_system_prompt(include_memory=True)
            print(f"[Working memory reloaded ({len(system_prompt)} chars)]")
            continue

        # ── Build message and call API ──────────────────────────
        messages.append({"role": "user", "content": format_user_message(user_input)})

        # Write context snapshot before calling the model (Layer 1)
        turn_num = session_stats.turns + 1
        snapshot = write_context_snapshot(
            turn=turn_num,
            messages=messages,
            system_prompt=system_prompt,
            model=ModelTier.SONNET.value,
            session_id=session_stats.session_id,
        )

        try:
            response = client.chat(
                messages=messages,
                system=system_prompt,
                model=ModelTier.SONNET,
                tools=ALL_TOOL_DEFINITIONS,
                mcp_servers=mcp_servers,
            )
        except Exception as e:
            print(f"\n[API Error: {e}]\n")
            messages.pop()  # Remove failed user message
            continue

        # Accumulate token usage from the initial response
        turn_alerts = accumulate(session_stats, response, ModelTier.SONNET)

        # ── Process response (handles tool use cycles) ──────────
        assistant_text, final_response, tool_alerts = process_response(
            client=client,
            response=response,
            messages=messages,
            system_prompt=system_prompt,
            tools=ALL_TOOL_DEFINITIONS,
            mcp_servers=mcp_servers,
            session_stats=session_stats,
            model_tier=ModelTier.SONNET,
            turn=turn_num,
        )
        turn_alerts.extend(tool_alerts)

        # Increment turn and persist stats
        session_stats.turns += 1
        # Update context_transparency from the snapshot taken before this turn
        session_stats.context_transparency["interface_turns_visible"] = snapshot.get(
            "interface_turns_visible", 0
        )
        session_stats.context_transparency["model_context_segments"] = snapshot.get(
            "segment_names", []
        )
        session_stats.context_transparency[
            "estimated_tokens_not_visible_in_interface"
        ] = snapshot.get("non_interface_tokens", 0)
        write_stats(session_stats, ModelTier.SONNET)

        # Write delta report after stats so both files are in sync (Layer 3)
        generate_delta_report(
            turn=turn_num,
            messages=messages,
            system_prompt=system_prompt,
            session_id=session_stats.session_id,
        )

        print(f"\nTwin > {assistant_text}\n")

        # ── Show token usage ────────────────────────────────────
        if final_response.usage:
            print(
                f"  [{final_response.model} | "
                f"in: {final_response.usage.input_tokens} | "
                f"out: {final_response.usage.output_tokens} | "
                f"session: {session_stats.total_input_tokens + session_stats.total_output_tokens:,} tokens]"
            )
            print()

        # Print context threshold alerts
        for alert in turn_alerts:
            print(f"  {alert}")

        # After each response, print actual message history size
        total_chars = sum(
            len(str(m.get("content", ""))) 
            for m in messages
        )
        print(f"  [history: {len(messages)} messages | ~{total_chars:,} chars]")



def main() -> None:
    """Entry point."""
    run_conversation()


if __name__ == "__main__":
    main()