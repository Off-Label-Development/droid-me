"""Shared pytest fixtures for the droid-me test suite.

Provides:
- tmp_memory_dir: A temporary directory tree mimicking /twin/memories/
- mock_anthropic_response: A minimal Anthropic Message stub
- mock_tool_use_response: An Anthropic Message stub with tool_use stop reason
"""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from twin.config.settings import MODEL_SONNET


# ── Filesystem fixtures ─────────────────────────────────────────


@pytest.fixture
def tmp_memory_dir(tmp_path: Path) -> Path:
    """Create a temporary memory directory tree with sample markdown files.

    Mirrors the structure of /twin/memories/ for tests that exercise
    memory loading without touching production files.
    """
    memory_root = tmp_path / "memories"

    # identity/
    identity_dir = memory_root / "identity"
    identity_dir.mkdir(parents=True)
    (identity_dir / "profile.md").write_text("# Profile\nthe user is a data scientist.", encoding="utf-8")

    # active/ — Tier 2, should be skipped by load_working_memory
    active_dir = memory_root / "active"
    active_dir.mkdir(parents=True)
    (active_dir / "task_queue.md").write_text("# Tasks\n- Build test suite", encoding="utf-8")
    (active_dir / "decisions_log.md").write_text("# Decisions\n- Use pytest", encoding="utf-8")
    (active_dir / "current_projects.md").write_text("# Projects\n- droid-me", encoding="utf-8")

    # meta/ — interaction_patterns.md is Tier 1; feedback_log.md is Tier 2
    meta_dir = memory_root / "meta"
    meta_dir.mkdir(parents=True)
    (meta_dir / "interaction_patterns.md").write_text("# Patterns\nLead with answers.", encoding="utf-8")
    (meta_dir / "feedback_log.md").write_text("# Feedback\nSome feedback.", encoding="utf-8")

    # knowledge/
    knowledge_dir = memory_root / "knowledge"
    knowledge_dir.mkdir(parents=True)
    (knowledge_dir / "notes.md").write_text("# Notes\nSome knowledge here.", encoding="utf-8")

    # archive/ — should be skipped by load_working_memory
    archive_dir = memory_root / "archive"
    archive_dir.mkdir(parents=True)
    (archive_dir / "old.md").write_text("# Old\nArchived content.", encoding="utf-8")

    # friction_log.md — should be skipped by load_working_memory
    (memory_root / "friction_log.md").write_text("# Friction\nSome friction.", encoding="utf-8")

    return memory_root


@pytest.fixture
def tmp_writable_dir(tmp_path: Path) -> Path:
    """Return a writable scratch directory for filesystem tool tests."""
    scratch = tmp_path / "scratch"
    scratch.mkdir(parents=True)
    return scratch


# ── Anthropic response stubs ────────────────────────────────────


def _make_text_block(text: str) -> SimpleNamespace:
    """Build a minimal text content block stub."""
    return SimpleNamespace(type="text", text=text)


def _make_tool_use_block(
    tool_id: str, tool_name: str, tool_input: dict
) -> SimpleNamespace:
    """Build a minimal tool_use content block stub."""
    return SimpleNamespace(
        type="tool_use",
        id=tool_id,
        name=tool_name,
        input=tool_input,
    )


def _make_usage(input_tokens: int = 100, output_tokens: int = 50) -> SimpleNamespace:
    """Build a minimal usage stub."""
    return SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens)


@pytest.fixture
def mock_text_response() -> SimpleNamespace:
    """Return an Anthropic Message stub with a single text block and end_turn stop."""
    return SimpleNamespace(
        id="msg_test_001",
        type="message",
        role="assistant",
        model=MODEL_SONNET,
        stop_reason="end_turn",
        content=[_make_text_block("Hello, I am your digital twin.")],
        usage=_make_usage(100, 50),
    )


@pytest.fixture
def mock_tool_use_response() -> SimpleNamespace:
    """Return an Anthropic Message stub that triggers tool use."""
    return SimpleNamespace(
        id="msg_test_002",
        type="message",
        role="assistant",
        model=MODEL_SONNET,
        stop_reason="tool_use",
        content=[
            _make_text_block("Let me search for that."),
            _make_tool_use_block(
                tool_id="tu_001",
                tool_name="fs_read",
                tool_input={"filepath": "memories/active/task_queue.md"},
            ),
        ],
        usage=_make_usage(200, 30),
    )


@pytest.fixture
def mock_model_client(mock_text_response: SimpleNamespace) -> MagicMock:
    """Return a MagicMock ModelClient whose chat() returns mock_text_response."""
    client = MagicMock()
    client.chat.return_value = mock_text_response
    return client
