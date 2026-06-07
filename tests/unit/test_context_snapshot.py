"""Unit tests for twin.agent.context_snapshot.

Covers:
- _estimate_tokens: min-1 floor, proportional to char count
- write_context_snapshot: segment creation, token counting, file I/O,
  system-prompt splitting with/without memory marker, message categorisation,
  non-fatal on I/O error
- generate_delta_report: system prompt always hidden, user/assistant text
  visible, tool results hidden, tool-use assistant blocks visible-but-partial,
  summary counts, file I/O, non-fatal on I/O error
"""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

import twin.agent.context_snapshot as cs_module
from twin.agent.context_snapshot import (
    _estimate_tokens,
    generate_delta_report,
    write_context_snapshot,
)
from twin.config.settings import MODEL_SONNET


# ── Fixtures ────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def patch_scratch_dir(tmp_path: Path, monkeypatch):
    """Redirect SCRATCH_DIR to tmp_path so no real /twin/scratch is touched."""
    scratch = tmp_path / "scratch"
    scratch.mkdir(parents=True)
    monkeypatch.setattr(cs_module, "SCRATCH_DIR", scratch)
    return scratch


# Convenience builders

def _sys_prompt_no_memory() -> str:
    return "You are a helpful assistant. Be concise and direct."


def _sys_prompt_with_memory() -> str:
    return (
        "You are the user's digital twin.\n\n"
        "## Working Memory\n\n"
        "### identity/profile.md\nthe user Dana, data scientist."
    )


def _user_message(text: str) -> dict:
    return {"role": "user", "content": text}


def _assistant_message(text: str) -> dict:
    return {"role": "assistant", "content": text}


def _tool_result_message(tool_use_id: str = "tu_01", content: str = "result") -> dict:
    return {
        "role": "user",
        "content": [{"type": "tool_result", "tool_use_id": tool_use_id, "content": content}],
    }


def _tool_use_message(tool_id: str = "tu_01", name: str = "fs_read") -> dict:
    return {
        "role": "assistant",
        "content": [
            {"type": "text", "text": "Let me check that."},
            {"type": "tool_use", "id": tool_id, "name": name, "input": {"filepath": "file.md"}},
        ],
    }


# ── _estimate_tokens ─────────────────────────────────────────────


class TestEstimateTokens:
    def test_empty_string_returns_one(self):
        assert _estimate_tokens("") == 1

    def test_four_chars_is_one_token(self):
        assert _estimate_tokens("abcd") == 1

    def test_eight_chars_is_two_tokens(self):
        assert _estimate_tokens("abcdefgh") == 2

    def test_thousand_chars_is_250_tokens(self):
        assert _estimate_tokens("x" * 1000) == 250

    def test_minimum_floor_for_short_string(self):
        assert _estimate_tokens("hi") == 1


# ── write_context_snapshot ───────────────────────────────────────


class TestWriteContextSnapshot:
    def test_returns_dict(self):
        snap = write_context_snapshot(1, [], _sys_prompt_no_memory(), "model-x", "sess01")
        assert isinstance(snap, dict)

    def test_required_keys_present(self):
        snap = write_context_snapshot(1, [], _sys_prompt_no_memory(), "model-x", "sess01")
        for key in (
            "turn", "session_id", "timestamp", "model",
            "segments", "segment_names", "total_estimated_tokens",
            "interface_turns_visible", "non_interface_tokens", "message_count",
        ):
            assert key in snap, f"Missing key: {key}"

    def test_turn_and_session_id_recorded(self):
        snap = write_context_snapshot(7, [], _sys_prompt_no_memory(), "m", "abc")
        assert snap["turn"] == 7
        assert snap["session_id"] == "abc"

    def test_model_recorded(self):
        snap = write_context_snapshot(1, [], _sys_prompt_no_memory(), MODEL_SONNET, "s")
        assert snap["model"] == MODEL_SONNET

    def test_no_memory_marker_creates_single_system_prompt_segment(self):
        snap = write_context_snapshot(1, [], _sys_prompt_no_memory(), "m", "s")
        names = snap["segment_names"]
        assert "system_prompt" in names
        assert "memory_files" not in names
        assert "system_prompt_identity" not in names

    def test_memory_marker_splits_into_identity_and_memory_segments(self):
        snap = write_context_snapshot(1, [], _sys_prompt_with_memory(), "m", "s")
        names = snap["segment_names"]
        assert "system_prompt_identity" in names
        assert "memory_files" in names
        assert "system_prompt" not in names

    def test_empty_messages_no_history_segment(self):
        snap = write_context_snapshot(1, [], _sys_prompt_no_memory(), "m", "s")
        assert "conversation_history" not in snap["segment_names"]

    def test_user_text_counted_as_interface_turn(self):
        messages = [_user_message("Hello"), _user_message("World")]
        snap = write_context_snapshot(1, messages, _sys_prompt_no_memory(), "m", "s")
        assert snap["interface_turns_visible"] == 2

    def test_tool_result_not_counted_as_interface_turn(self):
        messages = [_user_message("Hi"), _tool_result_message()]
        snap = write_context_snapshot(1, messages, _sys_prompt_no_memory(), "m", "s")
        assert snap["interface_turns_visible"] == 1

    def test_tool_result_counted_in_non_interface_tokens(self):
        messages = [_tool_result_message(content="x" * 400)]  # 100 tokens
        snap_no_tool = write_context_snapshot(1, [], _sys_prompt_no_memory(), "m", "s")
        snap_with_tool = write_context_snapshot(1, messages, _sys_prompt_no_memory(), "m", "s")
        assert snap_with_tool["non_interface_tokens"] > snap_no_tool["non_interface_tokens"]

    def test_tool_results_segment_present_when_tool_results_exist(self):
        messages = [_tool_result_message()]
        snap = write_context_snapshot(1, messages, _sys_prompt_no_memory(), "m", "s")
        assert "tool_results" in snap["segment_names"]

    def test_assistant_message_counted_in_history(self):
        messages = [_assistant_message("I will help.")]
        snap = write_context_snapshot(1, messages, _sys_prompt_no_memory(), "m", "s")
        assert "conversation_history" in snap["segment_names"]

    def test_total_tokens_is_sum_of_segment_tokens(self):
        messages = [_user_message("Hello")]
        snap = write_context_snapshot(1, messages, _sys_prompt_no_memory(), "m", "s")
        total = sum(s.get("tokens", 0) for s in snap["segments"])
        assert snap["total_estimated_tokens"] == total

    def test_message_count_matches_messages_list(self):
        messages = [_user_message("a"), _assistant_message("b"), _tool_result_message()]
        snap = write_context_snapshot(1, messages, _sys_prompt_no_memory(), "m", "s")
        assert snap["message_count"] == 3

    def test_writes_file_to_scratch_dir(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        write_context_snapshot(3, [], _sys_prompt_no_memory(), "m", "sess")
        assert (scratch / "context_snapshot_3.json").exists()

    def test_written_file_is_valid_json(self, tmp_path: Path):
        scratch = tmp_path / "scratch"
        write_context_snapshot(1, [_user_message("hi")], _sys_prompt_no_memory(), "m", "s")
        raw = (scratch / "context_snapshot_1.json").read_text(encoding="utf-8")
        payload = json.loads(raw)
        assert payload["turn"] == 1

    def test_is_non_fatal_on_io_error(self, tmp_path: Path, monkeypatch):
        """A broken scratch dir must not raise — returns snapshot dict silently."""
        bad_dir = tmp_path / "blocked.txt"
        bad_dir.write_text("not a dir")  # file, not a directory
        monkeypatch.setattr(cs_module, "SCRATCH_DIR", bad_dir)
        # Should not raise; returns a dict
        snap = write_context_snapshot(1, [], _sys_prompt_no_memory(), "m", "s")
        assert isinstance(snap, dict)

    def test_memory_segment_non_interface_tokens_includes_both_halves(self):
        prompt = _sys_prompt_with_memory()
        snap = write_context_snapshot(1, [], prompt, "m", "s")
        # Identity + memory tokens both count as non-interface
        identity_tokens = next(
            s["tokens"] for s in snap["segments"] if s["name"] == "system_prompt_identity"
        )
        memory_tokens = next(
            s["tokens"] for s in snap["segments"] if s["name"] == "memory_files"
        )
        assert snap["non_interface_tokens"] >= identity_tokens + memory_tokens


# ── generate_delta_report ─────────────────────────────────────────


class TestGenerateDeltaReport:
    def _read_report(self, tmp_path: Path, session_id: str) -> dict:
        scratch = tmp_path / "scratch"
        return json.loads((scratch / f"delta_report_{session_id}.json").read_text())

    def test_writes_report_file(self, tmp_path: Path):
        generate_delta_report(1, [], _sys_prompt_no_memory(), "sess01")
        assert (tmp_path / "scratch" / "delta_report_sess01.json").exists()

    def test_report_has_required_keys(self, tmp_path: Path):
        generate_delta_report(1, [], _sys_prompt_no_memory(), "sess01")
        report = self._read_report(tmp_path, "sess01")
        for key in ("session_id", "turn", "timestamp", "interface_visible",
                    "hidden_from_interface", "summary"):
            assert key in report, f"Missing key: {key}"

    def test_session_id_and_turn_recorded(self, tmp_path: Path):
        generate_delta_report(5, [], _sys_prompt_no_memory(), "sess99")
        report = self._read_report(tmp_path, "sess99")
        assert report["session_id"] == "sess99"
        assert report["turn"] == 5

    def test_system_prompt_always_in_hidden(self, tmp_path: Path):
        generate_delta_report(1, [], _sys_prompt_no_memory(), "s1")
        report = self._read_report(tmp_path, "s1")
        hidden_types = [h["type"] for h in report["hidden_from_interface"]]
        assert "system_prompt" in hidden_types

    def test_short_system_prompt_not_truncated_in_preview(self, tmp_path: Path):
        short_prompt = "short"
        generate_delta_report(1, [], short_prompt, "s2")
        report = self._read_report(tmp_path, "s2")
        sp = next(h for h in report["hidden_from_interface"] if h["type"] == "system_prompt")
        assert sp["preview"] == "short"

    def test_long_system_prompt_truncated_in_preview(self, tmp_path: Path):
        long_prompt = "x" * 300
        generate_delta_report(1, [], long_prompt, "s3")
        report = self._read_report(tmp_path, "s3")
        sp = next(h for h in report["hidden_from_interface"] if h["type"] == "system_prompt")
        assert sp["preview"].endswith("…")
        assert len(sp["preview"]) <= 202  # 200 chars + ellipsis

    def test_user_text_message_in_interface_visible(self, tmp_path: Path):
        messages = [_user_message("Hello there")]
        generate_delta_report(1, messages, _sys_prompt_no_memory(), "s4")
        report = self._read_report(tmp_path, "s4")
        visible_roles = [v["role"] for v in report["interface_visible"]]
        assert "user" in visible_roles

    def test_assistant_text_message_in_interface_visible(self, tmp_path: Path):
        messages = [_assistant_message("Here is the answer.")]
        generate_delta_report(1, messages, _sys_prompt_no_memory(), "s5")
        report = self._read_report(tmp_path, "s5")
        visible_roles = [v["role"] for v in report["interface_visible"]]
        assert "assistant" in visible_roles

    def test_tool_result_message_in_hidden(self, tmp_path: Path):
        messages = [_tool_result_message("tu_1", "the result")]
        generate_delta_report(1, messages, _sys_prompt_no_memory(), "s6")
        report = self._read_report(tmp_path, "s6")
        hidden_types = [h["type"] for h in report["hidden_from_interface"]]
        assert "tool_results" in hidden_types

    def test_tool_result_preview_content_captured(self, tmp_path: Path):
        messages = [_tool_result_message("tu_1", "important result data")]
        generate_delta_report(1, messages, _sys_prompt_no_memory(), "s7")
        report = self._read_report(tmp_path, "s7")
        tool_entry = next(
            h for h in report["hidden_from_interface"] if h["type"] == "tool_results"
        )
        assert "important result data" in tool_entry["results"][0]["content_preview"]

    def test_tool_use_assistant_message_in_interface_visible(self, tmp_path: Path):
        messages = [_tool_use_message("tu_2", "qdrant_search")]
        generate_delta_report(1, messages, _sys_prompt_no_memory(), "s8")
        report = self._read_report(tmp_path, "s8")
        assert len(report["interface_visible"]) == 1
        entry = report["interface_visible"][0]
        assert "tool_calls" in entry
        assert entry["tool_calls"][0]["name"] == "qdrant_search"

    def test_summary_visible_count(self, tmp_path: Path):
        messages = [
            _user_message("Q1"),
            _assistant_message("A1"),
            _tool_result_message(),   # hidden
        ]
        generate_delta_report(1, messages, _sys_prompt_no_memory(), "s9")
        report = self._read_report(tmp_path, "s9")
        # 2 visible (user text + assistant text), 2 hidden (system prompt + tool results)
        assert report["summary"]["visible_messages"] == 2
        assert report["summary"]["hidden_segments"] == 2

    def test_summary_total_hidden_tokens_positive(self, tmp_path: Path):
        generate_delta_report(1, [], _sys_prompt_no_memory(), "s10")
        report = self._read_report(tmp_path, "s10")
        # At minimum the system prompt tokens contribute
        assert report["summary"]["total_hidden_tokens"] > 0

    def test_empty_messages_one_hidden_segment(self, tmp_path: Path):
        generate_delta_report(1, [], _sys_prompt_no_memory(), "s11")
        report = self._read_report(tmp_path, "s11")
        assert report["summary"]["hidden_segments"] == 1  # only system_prompt

    def test_is_non_fatal_on_io_error(self, tmp_path: Path, monkeypatch):
        """A broken scratch dir must not raise."""
        bad_dir = tmp_path / "blocked.txt"
        bad_dir.write_text("not a dir")
        monkeypatch.setattr(cs_module, "SCRATCH_DIR", bad_dir)
        # Should not raise
        generate_delta_report(1, [], _sys_prompt_no_memory(), "s_fail")

    def test_written_file_is_valid_json(self, tmp_path: Path):
        generate_delta_report(1, [_user_message("hi")], _sys_prompt_no_memory(), "sj")
        raw = (tmp_path / "scratch" / "delta_report_sj.json").read_text()
        report = json.loads(raw)
        assert report["session_id"] == "sj"

    def test_multiple_tool_results_in_single_message(self, tmp_path: Path):
        msg = {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": "tu_a", "content": "result a"},
                {"type": "tool_result", "tool_use_id": "tu_b", "content": "result b"},
            ],
        }
        generate_delta_report(1, [msg], _sys_prompt_no_memory(), "multi")
        report = self._read_report(tmp_path, "multi")
        entry = next(
            h for h in report["hidden_from_interface"] if h["type"] == "tool_results"
        )
        assert entry["count"] == 2
