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
) -> tuple[str, Any]:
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
    Returns:
        Final text response from Claude.
    """
    max_iterations = 10  # Safety valve
    iteration = 0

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
                    result = execute_tool(block.name, block.input)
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
            model=ModelTier.SONNET,
            tools=tools,
            mcp_servers=mcp_servers,
        )

    # Extract final text
    text_parts = []
    for block in response.content:
        if block.type == "text":
            text_parts.append(block.text)

    final_text = "\n".join(text_parts) if text_parts else "[No text response]"

    # Add final assistant message to history
    messages.append({"role": "assistant", "content": final_text})

    return final_text, response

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
            print("[Context cleared]")
            continue
        if user_input.lower() == "reload":
            system_prompt = build_system_prompt(include_memory=True)
            print(f"[Working memory reloaded ({len(system_prompt)} chars)]")
            continue

        # ── Build message and call API ──────────────────────────
        messages.append({"role": "user", "content": format_user_message(user_input)})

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

        # ── Process response (handles tool use cycles) ──────────
        assistant_text, final_response = process_response(
            client=client,
            response=response,
            messages=messages,
            system_prompt=system_prompt,
            tools=ALL_TOOL_DEFINITIONS,
            mcp_servers=mcp_servers,
        )

        print(f"\nTwin > {assistant_text}\n")

        # ── Show token usage ────────────────────────────────────
        if final_response.usage:
            print(
                f"  [{final_response.model} | "
                f"in: {final_response.usage.input_tokens} | "
                f"out: {final_response.usage.output_tokens}]"
            )
            print()
        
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