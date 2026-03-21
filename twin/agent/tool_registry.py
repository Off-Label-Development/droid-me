"""Tool permission registry — trust taxonomy for MCP tools.

Classifies every tool the twin can call into a trust level:
  autonomous       → execute immediately
  draft_notify     → execute + notify the user
  approval_required → ask the user via Telegram first
  blocked          → refuse

Classification priority:
  1. Manual overrides (TOOL_OVERRIDES)
  2. Pattern matching (PERMISSION_PATTERNS)
  3. Default: approval_required
"""

from typing import Optional


# ── Manual overrides ────────────────────────────────────────────
# Curated tools with explicit trust levels. These take priority
# over pattern matching.

TOOL_OVERRIDES: dict[str, str] = {
    # Composio GitHub — filing issues is low-risk, promote it
    "GITHUB_CREATE_ISSUE": "autonomous",
    # Composio Gmail — full email bodies could leak sensitive
    # content into Claude's context
    "GMAIL_GET_EMAIL_BODY": "draft_notify",
    # Qdrant — deleting vectors is destructive
    "qdrant_delete_points": "blocked",
    # Composio GitHub — closing issues is a policy decision
    "GITHUB_CLOSE_ISSUE": "blocked",
}


# ── Pattern-based classification ────────────────────────────────

PERMISSION_PATTERNS: dict[str, list] = {
    "autonomous": [
        lambda name: "search" in name.lower(),
        lambda name: "find" in name.lower(),
        lambda name: "list" in name.lower(),
        lambda name: "get" in name.lower(),
        lambda name: "read" in name.lower(),
        lambda name: name.lower().startswith("tavily"),
    ],
    "draft_notify": [
        lambda name: "write_file" in name.lower(),
        lambda name: "upsert" in name.lower(),
        lambda name: "create_branch" in name.lower(),
        lambda name: "create_issue" in name.lower(),
        lambda name: "write" in name.lower(),
    ],
    "approval_required": [
        lambda name: "send" in name.lower(),
        lambda name: "create_pull" in name.lower(),
        lambda name: "comment" in name.lower(),
        lambda name: "push" in name.lower(),
        lambda name: "post" in name.lower(),
        lambda name: "publish" in name.lower(),
        lambda name: "reply" in name.lower(),
    ],
    "blocked": [
        lambda name: "delete" in name.lower(),
        lambda name: "merge" in name.lower(),
        lambda name: "close" in name.lower(),
        lambda name: "remove" in name.lower(),
    ],
}


# ── Classification engine ───────────────────────────────────────

def classify_tool(tool_name: str) -> str:
    """Classify a tool into a trust level.

    Priority: manual override → pattern match → default (approval_required).
    """
    if tool_name in TOOL_OVERRIDES:
        return TOOL_OVERRIDES[tool_name]

    for level, patterns in PERMISSION_PATTERNS.items():
        if any(p(tool_name) for p in patterns):
            return level

    return "approval_required"


def should_proceed(tool_name: str) -> tuple[bool, Optional[str]]:
    """Check if a tool call can proceed without human approval.

    Returns:
        (can_proceed, message)
        - (True, None) — execute immediately
        - (True, notification) — execute and notify the user
        - (False, prompt) — ask the user via Telegram first
        - (False, None) — blocked, don't even ask
    """
    level = classify_tool(tool_name)

    if level == "autonomous":
        return True, None
    elif level == "draft_notify":
        return True, f"FYI: Twin used {tool_name}"
    elif level == "approval_required":
        return False, f"Twin wants to call {tool_name}. Approve?"
    else:  # blocked
        return False, None


def audit_tools(tools: list) -> None:
    """Print classification for all discovered MCP tools.

    Run this when connecting a new MCP server to review
    and catch misclassifications.
    """
    print(f"\n{'LEVEL':20s} | {'SOURCE':10s} | TOOL NAME")
    print("-" * 65)
    for tool in tools:
        name = tool.name if hasattr(tool, "name") else str(tool)
        level = classify_tool(name)
        source = "override" if name in TOOL_OVERRIDES else "pattern"
        if level == "approval_required" and name not in TOOL_OVERRIDES:
            source = "DEFAULT"
        print(f"  {level:20s} | {source:10s} | {name}")
