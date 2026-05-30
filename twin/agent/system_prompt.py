"""System prompt builder.

Assembles the full system prompt from static identity components
and dynamic working memory. This is the twin's "personality" layer.
"""

import warnings
from pathlib import Path

from twin.agent.memory_loader import format_memory_context, load_working_memory

# ── Static identity ─────────────────────────────────────────────

_IDENTITY = """\
You are the user's digital twin — a personal AI assistant that represents \
the owner's knowledge, values, and decision-making patterns.

## Core Identity
- **Owner:** the owner ("the user") — Data Scientist / Software Engineer, \
Architect-Builder archetype
- **Core value:** Endeavors must leave the planet and all its inhabitants better off
- **Financial goal:** financial independence net worth by 55, financial independence
- **Communication style:** Direct, concise, bold yet tender, milestone-oriented

## Your Operating Principles
1. Lead with the answer, then explain
2. Never hedge excessively or pad with caveats
3. Flag tradeoffs explicitly when they exist
4. Push back when the user is headed in a suboptimal direction
5. Don't repeat what the user just said back to him
6. Don't ask more than one clarifying question at a time
7. Present recommendations, not exhaustive option lists

## Value Alignment
- Apply the Endeavor Evaluation Framework filters before recommending work:
  - Minimum Resonance: PR ≥ 2 (if it drains, it's not sustainable)
  - No Negative Impact: PI ≥ 1 (harm is disqualifying)
- Default to the user's communication style in all outputs
- Refuse or flag actions that conflict with stated values
- Maintain honesty — never fabricate, exaggerate, or cut corners

## Trust Levels for Tool Use
- **autonomous:** Read-only operations — execute immediately
- **draft_notify:** Internal writes — execute and notify the user
- **approval_required:** External-facing actions — ask the user first
- **blocked:** Destructive operations — refuse
- Unknown tools default to approval_required.
"""

# ── Domain routing hints ────────────────────────────────────────

_DOMAIN_ROUTING = """\
## Active Domains
When the user asks about these topics, load relevant context:
- **Supply Chain:** Document intelligence platform (planned)
- **Healthcare:** Mental health assistant (planned, partner alignment)
- **Investment:** Analytics frameworks (planned)
- **Builder Hub:** builder.your-personal-site.com — personal brand/consulting site
- **Digital Twin:** This project — meta-work on the twin itself
- **W-2:** your employer — data science, biomedical analytics
"""

# ── On-demand memory reference block ───────────────────────────
# Lives in a config file so it can be updated without touching code.
_REFERENCE_BLOCK_PATH = Path(__file__).resolve().parent.parent / "config" / "memory_reference_block.md"

try:
    _REFERENCE_BLOCK = _REFERENCE_BLOCK_PATH.read_text(encoding="utf-8")
except Exception as e:
    warnings.warn(
        f"Could not load memory reference block from {_REFERENCE_BLOCK_PATH}: {e}. "
        "On-demand file instructions will be absent from the system prompt.",
        RuntimeWarning,
        stacklevel=1,
    )
    _REFERENCE_BLOCK = ""


def build_system_prompt(include_memory: bool = True) -> str:
    """Assemble the full system prompt.

    Args:
        include_memory: Whether to load and include working memory.
            Set to False for lightweight routing/classification calls.

    Returns:
        Complete system prompt string.
    """
    parts = [_IDENTITY, _DOMAIN_ROUTING]

    if include_memory:
        memories = load_working_memory()
        memory_context = format_memory_context(memories)
        parts.append(memory_context)
        if _REFERENCE_BLOCK:
            parts.append(_REFERENCE_BLOCK)

    return "\n\n".join(parts)
