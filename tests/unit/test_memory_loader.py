"""Unit tests for twin.agent.memory_loader.

Covers:
- load_working_memory() with tmp directory
- load_working_memory() returns empty dict when directory missing
- load_working_memory() skips archive/ and friction_log.md
- load_working_memory() skips Tier 2 paths: active/ and meta/feedback_log.md
- format_memory_context() groups files by section
- format_memory_context() returns placeholder when memories empty
"""

from pathlib import Path

import pytest

from twin.agent.memory_loader import format_memory_context, load_working_memory


# ── load_working_memory ─────────────────────────────────────────


class TestLoadWorkingMemory:
    def test_loads_markdown_files(self, tmp_memory_dir: Path):
        memories = load_working_memory(memory_dir=tmp_memory_dir)

        assert "identity/profile.md" in memories
        assert "knowledge/notes.md" in memories

    def test_loads_meta_interaction_patterns(self, tmp_memory_dir: Path):
        memories = load_working_memory(memory_dir=tmp_memory_dir)

        assert "meta/interaction_patterns.md" in memories

    def test_skips_archive_directory(self, tmp_memory_dir: Path):
        memories = load_working_memory(memory_dir=tmp_memory_dir)

        keys = list(memories.keys())
        assert not any("archive" in k for k in keys)

    def test_skips_friction_log(self, tmp_memory_dir: Path):
        memories = load_working_memory(memory_dir=tmp_memory_dir)

        assert "friction_log.md" not in memories

    def test_skips_active_directory(self, tmp_memory_dir: Path):
        """Tier 2: active/ files should not be pre-loaded."""
        memories = load_working_memory(memory_dir=tmp_memory_dir)

        keys = list(memories.keys())
        assert not any("active" in k for k in keys)

    def test_skips_feedback_log(self, tmp_memory_dir: Path):
        """Tier 2: meta/feedback_log.md should not be pre-loaded."""
        memories = load_working_memory(memory_dir=tmp_memory_dir)

        assert "meta/feedback_log.md" not in memories

    def test_returns_empty_dict_for_missing_directory(self, tmp_path: Path):
        non_existent = tmp_path / "does_not_exist"
        memories = load_working_memory(memory_dir=non_existent)

        assert memories == {}

    def test_content_matches_file(self, tmp_memory_dir: Path):
        memories = load_working_memory(memory_dir=tmp_memory_dir)

        assert "the user is a data scientist" in memories["identity/profile.md"]
        assert "Lead with answers" in memories["meta/interaction_patterns.md"]

    def test_returns_error_string_for_unreadable_file(self, tmp_memory_dir: Path, monkeypatch):
        """If a file raises on read_text, the error is captured as a string value."""
        original_read = Path.read_text

        def bad_read(self, *args, **kwargs):
            if self.name == "profile.md":
                raise OSError("Permission denied")
            return original_read(self, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", bad_read)
        memories = load_working_memory(memory_dir=tmp_memory_dir)

        assert "Error reading file" in memories.get("identity/profile.md", "")

    def test_skips_logs_directory(self, tmp_memory_dir: Path):
        logs_dir = tmp_memory_dir / "logs"
        logs_dir.mkdir()
        (logs_dir / "webhook.log.md").write_text("# Logs", encoding="utf-8")

        memories = load_working_memory(memory_dir=tmp_memory_dir)
        assert not any("logs" in k for k in memories)


# ── format_memory_context ───────────────────────────────────────


class TestFormatMemoryContext:
    def test_returns_placeholder_for_empty_memories(self):
        result = format_memory_context({})
        assert "[No working memory files found.]" in result

    def test_contains_working_memory_header(self):
        memories = {"identity/profile.md": "# Profile\nSome content."}
        result = format_memory_context(memories)
        assert "## Working Memory" in result

    def test_groups_files_by_directory(self):
        memories = {
            "identity/profile.md": "Identity content",
            "knowledge/notes.md": "Knowledge content",
        }
        result = format_memory_context(memories)

        assert "[IDENTITY]" in result
        assert "[KNOWLEDGE]" in result

    def test_includes_file_paths_as_headers(self):
        memories = {"identity/profile.md": "My profile"}
        result = format_memory_context(memories)
        assert "identity/profile.md" in result

    def test_includes_file_contents(self):
        memories = {"knowledge/notes.md": "Important knowledge here."}
        result = format_memory_context(memories)
        assert "Important knowledge here." in result

    def test_root_level_files_grouped_as_root(self):
        memories = {"standalone.md": "Top-level file content."}
        result = format_memory_context(memories)
        assert "[ROOT]" in result
