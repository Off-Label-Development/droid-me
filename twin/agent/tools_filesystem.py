"""Filesystem tools — sandboxed file operations.

Direct tool implementations (Option B). Restricted to:
  - /twin/memories/   (working memory)
  - /twin/outputs/    (deliverables)
  - /twin/inbox/      (incoming files)
  - /twin/scratch/    (temporary workspace)

Security: all paths are resolved and validated against the
allowed roots before any operation executes.
"""

from pathlib import Path
from typing import Any, Optional

from twin.config.settings import (
    MEMORIES_DIR,
    OUTPUTS_DIR,
    INBOX_DIR,
    SCRATCH_DIR,
    DOCS_DIR,
    TWIN_ROOT,
    PROJECT_ROOT
)


# ── Allowed directories ─────────────────────────────────────────
# Read + write
WRITABLE_ROOTS: list[Path] = [
    MEMORIES_DIR,
    OUTPUTS_DIR,
    INBOX_DIR,
    SCRATCH_DIR,
]   

# Read only
READABLE_ROOTS: list[Path] = [
    *WRITABLE_ROOTS,
    DOCS_DIR,
]

# ── Tool helpers: path resolution and validation ───────────────────


def _resolve_path(filepath: str) -> Path:
    """Resolve a file path relative to TWIN_ROOT.

    Args:
        filepath: Relative (to TWIN_ROOT) or absolute path.

    Returns:
        Resolved absolute Path.
    """
    path = Path(filepath)
    twin_path = TWIN_ROOT / path
    project_path = PROJECT_ROOT / path
    if path.is_absolute() and path.exists():
        return path.resolve()
    if project_path.exists():
        return project_path.resolve()
    return twin_path.resolve() # Default to resolving within TWIN_ROOT

def _validate_read_path(filepath: str) -> Path:
    """Resolve and validate a path is within allowed directories.

    Args:
        filepath: Relative (to TWIN_ROOT) or absolute path.

    Returns:
        Resolved absolute Path.

    Raises:
        PermissionError: If path escapes allowed directories.
    """
    # Handle relative paths (e.g., "memories/docs/builder-profile.md")
    resolved = _resolve_path(filepath)

    # Check against allowed roots
    for root in READABLE_ROOTS:
        try:
            resolved.relative_to(root.resolve())
            return resolved
        except ValueError:
            continue

    raise PermissionError(
        f"Access denied: '{filepath}' is outside allowed directories. "
        f"Allowed: {[str(r) for r in READABLE_ROOTS]}"
    )

def _validate_write_path(filepath: str) -> Path:
    """Resolve and validate a path is within writable directories.

    Args:
        filepath: Relative (to TWIN_ROOT) or absolute path.

    Returns:
        Resolved absolute Path.

    Raises:
        PermissionError: If path escapes writable directories.
    """
    # Handle relative paths (e.g., "memories/active/tasks.md")
    resolved = _resolve_path(filepath)

    # Check against writable roots
    for root in WRITABLE_ROOTS:
        try:
            resolved.relative_to(root.resolve())
            return resolved
        except ValueError:
            continue

    raise PermissionError(
        f"Access denied: '{filepath}' is outside writable directories. "
        f"Allowed: {[str(r) for r in WRITABLE_ROOTS]}"
    )


# ── Tool: fs_read ───────────────────────────────────────────────

def fs_read(filepath: str) -> str:
    """Read a file's contents.

    Args:
        filepath: Path relative to /twin/ (e.g., "memories/active/task_queue.md").

    Returns:
        File contents as string, or error message.
    """
    # Confirm path is valid
    try:
        path = _validate_read_path(filepath)
    except PermissionError as e:
        return str(e)

    # Check existence and type
    if not path.exists():
        return f"File not found: {filepath}"
    if not path.is_file():
        return f"Not a file: {filepath}"

    # Read and return content
    try:
        return path.read_text(encoding="utf-8")
    except Exception as e:
        return f"Error reading {filepath}: {e}"


# ── Tool: fs_write ──────────────────────────────────────────────

def fs_write(filepath: str, content: str) -> str:
    """Write content to a file. Creates parent directories if needed.

    Args:
        filepath: Path relative to /twin/ (e.g., "outputs/research/report.md").
        content: Text content to write.

    Returns:
        Confirmation message or error.
    """
    # Confirm path is valid
    try:
        path = _validate_write_path(filepath)
    except PermissionError as e:
        return str(e)

    # Ensure parent directories exist, then write content
    # TODO: consider atomic write (write to temp file then rename) for safety
    # TODO: consider file ownership and permissions with agent user
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return f"Written: {filepath} ({len(content)} chars)"
    except Exception as e:
        return f"Error writing {filepath}: {e}"


# ── Tool: fs_list ───────────────────────────────────────────────

def fs_list(directory: str, pattern: str = "*") -> str:
    """List files in a directory.

    Args:
        directory: Path relative to /twin/ (e.g., "memories/active").
        pattern: Glob pattern to filter files (default "*").

    Returns:
        Formatted file listing or error.
    """
    # Confirm directory is a valid path
    try:
        path = _validate_read_path(directory)
    except PermissionError as e:
        return str(e)

    # Check existence and type
    if not path.exists():
        return f"Directory not found: {directory}"
    if not path.is_dir():
        return f"Not a directory: {directory}"

    # List files with glob pattern
    try:
        files = sorted(path.rglob(pattern))
        if not files:
            return f"No files matching '{pattern}' in {directory}"

        entries = []
        for f in files:
            relative = f.relative_to(path)
            if f.is_file():
                size = f.stat().st_size
                entries.append(f"  {relative} ({size} bytes)")
            else:
                entries.append(f"  {relative}/")

        return f"Contents of {directory}:\n" + "\n".join(entries)
    except Exception as e:
        return f"Error listing {directory}: {e}"


# ── Anthropic tool definitions ──────────────────────────────────

FILESYSTEM_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "fs_read",
        "description": (
            "Read a file from the twin's filesystem. Use this to check "
            "current working memory files, read inbox items, or review "
            "previously generated outputs. Path is relative to /twin/ "
            "(e.g., 'memories/active/task_queue.md')."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": (
                        "File path relative to /twin/. Example: "
                        "'memories/active/task_queue.md'"
                    ),
                },
            },
            "required": ["filepath"],
        },
    },
    {
        "name": "fs_write",
        "description": (
            "Write content to a file in the twin's filesystem. Use this "
            "to update working memory, save research outputs, or create "
            "deliverables. Creates parent directories automatically. "
            "Path is relative to /twin/."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": (
                        "File path relative to /twin/. Example: "
                        "'outputs/research/report.md'"
                    ),
                },
                "content": {
                    "type": "string",
                    "description": "Text content to write to the file.",
                },
            },
            "required": ["filepath", "content"],
        },
    },
    {
        "name": "fs_list",
        "description": (
            "List files in a directory within the twin's filesystem. "
            "Use this to see what's in working memory, outputs, inbox, "
            "or scratch. Path is relative to /twin/."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": (
                        "Directory path relative to /twin/. Example: "
                        "'memories/active'"
                    ),
                },
                "pattern": {
                    "type": "string",
                    "description": "Glob pattern to filter (default '*').",
                },
            },
            "required": ["directory"],
        },
    },
]
