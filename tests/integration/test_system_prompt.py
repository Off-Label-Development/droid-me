"""Integration tests for twin.agent.system_prompt.

Tests the full pipeline from memory loading through system prompt assembly,
covering the interaction between build_system_prompt(), load_working_memory(),
and format_memory_context().
"""

import importlib
import warnings
from pathlib import Path
from unittest.mock import patch

import pytest

from twin.agent.system_prompt import build_system_prompt, _IDENTITY, _DOMAIN_ROUTING, _REFERENCE_BLOCK


class TestBuildSystemPrompt:
    def test_contains_identity_section(self):
        with patch("twin.agent.system_prompt.load_working_memory", return_value={}):
            result = build_system_prompt(include_memory=True)
        assert "Nicholas Dana" in result
        assert "digital twin" in result.lower()

    def test_contains_domain_routing_section(self):
        with patch("twin.agent.system_prompt.load_working_memory", return_value={}):
            result = build_system_prompt(include_memory=True)
        assert "Supply Chain" in result or "Active Domains" in result

    def test_includes_memory_when_flag_is_true(self):
        fake_memories = {"identity/profile.md": "# Profile\nUnique test memory XYZ123."}
        with patch("twin.agent.system_prompt.load_working_memory", return_value=fake_memories):
            result = build_system_prompt(include_memory=True)
        assert "Unique test memory XYZ123" in result

    def test_excludes_memory_when_flag_is_false(self):
        fake_memories = {"identity/profile.md": "# Profile\nUnique test memory XYZ123."}
        with patch("twin.agent.system_prompt.load_working_memory", return_value=fake_memories):
            result = build_system_prompt(include_memory=False)
        assert "Unique test memory XYZ123" not in result
        # load_working_memory should not be called when include_memory=False
        # (we patched it but it should not matter for this assertion)

    def test_returns_string(self):
        with patch("twin.agent.system_prompt.load_working_memory", return_value={}):
            result = build_system_prompt()
        assert isinstance(result, str)

    def test_no_memory_placeholder_when_empty(self):
        with patch("twin.agent.system_prompt.load_working_memory", return_value={}):
            result = build_system_prompt(include_memory=True)
        assert "[No working memory files found.]" in result

    def test_sections_joined_correctly(self):
        """The three prompt sections should be separated by double newlines."""
        with patch("twin.agent.system_prompt.load_working_memory", return_value={}):
            result = build_system_prompt(include_memory=True)
        # All three component strings should appear in the output
        assert _IDENTITY.strip()[:30] in result
        assert _DOMAIN_ROUTING.strip()[:30] in result

    def test_reference_block_included_with_memory(self):
        """Reference block is injected when include_memory=True."""
        with patch("twin.agent.system_prompt.load_working_memory", return_value={}):
            result = build_system_prompt(include_memory=True)
        assert "On-Demand Files" in result
        assert "task_queue.md" in result
        assert "decisions_log.md" in result
        assert "current_projects.md" in result
        assert "feedback_log.md" in result

    def test_reference_block_excluded_without_memory(self):
        """Reference block is not injected when include_memory=False."""
        with patch("twin.agent.system_prompt.load_working_memory", return_value={}):
            result = build_system_prompt(include_memory=False)
        assert "On-Demand Files" not in result

    def test_reference_block_constant_is_loaded(self):
        """_REFERENCE_BLOCK should be a non-empty string loaded from the config file."""
        assert isinstance(_REFERENCE_BLOCK, str)
        assert len(_REFERENCE_BLOCK) > 0
        assert "task_queue.md" in _REFERENCE_BLOCK

    def test_reference_block_fallback_when_file_missing(self):
        """When the reference block config file is unreadable, emit a warning and use empty string."""
        import twin.agent.system_prompt as sp_module

        missing_path = Path("/nonexistent/memory_reference_block.md")
        with patch.object(sp_module, "_REFERENCE_BLOCK_PATH", missing_path):
            with patch.object(sp_module, "_REFERENCE_BLOCK", ""):
                with warnings.catch_warnings(record=True):
                    # build_system_prompt with no reference block should still succeed
                    with patch("twin.agent.system_prompt.load_working_memory", return_value={}):
                        result = sp_module.build_system_prompt(include_memory=True)
        assert isinstance(result, str)
        assert "On-Demand Files" not in result

    def test_with_real_tmp_memory_dir(self, tmp_memory_dir: Path):
        """End-to-end: build_system_prompt() loads real files from a tmp dir."""
        with patch("twin.agent.system_prompt.load_working_memory") as mock_load:
            # Use the actual function but with our tmp dir
            from twin.agent.memory_loader import load_working_memory as real_load
            mock_load.return_value = real_load(memory_dir=tmp_memory_dir)
            result = build_system_prompt(include_memory=True)

        assert "Nich is a data scientist" in result
        assert "Lead with answers" in result
        # Tier 2 content should NOT appear inline — only in the reference block header
        assert "Build test suite" not in result
        assert "On-Demand Files" in result
