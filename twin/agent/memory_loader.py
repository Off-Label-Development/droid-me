"""Working memory loader.

Reads markdown files from /twin/memories/ and assembles them
into a context string for the system prompt. Deep memory (Qdrant)
queries are separate — this handles the "always loaded" layer only.
"""

from pathlib import Path
from typing import Optional

from twin.config.settings import MEMORIES_DIR


def load_working_memory(memory_dir: Optional[Path] = None) -> dict[str, str]:
    """Load all working memory files into a dict.

    Args:
        memory_dir: Override path for testing. Defaults to MEMORIES_DIR.

    Returns:
        Dict mapping relative file paths to their contents.
        Example: {"identity/profile.md": "# Who the user is..."}
    """
    root = memory_dir or MEMORIES_DIR
    memories: dict[str, str] = {}

    if not root.exists():
        return memories

    for filepath in sorted(root.rglob("*.md")):
        relative = filepath.relative_to(root)
        if 'archive' in relative.parts:
            continue  # skip archived files for autoloading
        if 'friction_log.md' in relative.parts:
            continue  # skip friction log files for autoloading
        if 'logs' in relative.parts:
            continue  # skip logs for autoloading
        try:
            memories[str(relative)] = filepath.read_text(encoding="utf-8")
        except Exception as e:
            memories[str(relative)] = f"[Error reading file: {e}]"

    return memories


def format_memory_context(memories: dict[str, str]) -> str:
    """Format loaded memories into a string for the system prompt.

    Groups files by directory (identity, active, knowledge, meta)
    and presents them in a readable format Claude can reference.

    Args:
        memories: Dict from load_working_memory().

    Returns:
        Formatted string ready for system prompt injection.
    """
    if not memories:
        return "[No working memory files found.]"

    sections: dict[str, list[str]] = {}

    for path, content in memories.items():
        # Group by top-level directory
        parts = path.split("/")
        section = parts[0] if len(parts) > 1 else "root"

        if section not in sections:
            sections[section] = []
        sections[section].append(f"### {path}\n{content}")

    output_parts = ["## Working Memory\n"]
    for section, entries in sections.items():
        output_parts.append(f"### [{section.upper()}]\n")
        output_parts.extend(entries)
        output_parts.append("")  # blank line between sections

    return "\n".join(output_parts)

