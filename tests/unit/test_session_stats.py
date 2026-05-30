"""Unit tests for twin.agent.session_stats.

Covers:
- init_session() creates a SessionStats with correct initial state
- accumulate() updates token counts and cost
- accumulate() emits alerts when thresholds are crossed
- accumulate() does not re-emit already-crossed thresholds
- accumulate() handles missing usage gracefully
- write_stats() writes a valid JSON file
- write_stats() is non-fatal when the scratch dir is unwritable
"""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from twin.agent.dispatcher import ModelTier
from twin.agent.session_stats import (
    ALERT_MESSAGES,
    ALERT_THRESHOLDS,
    CONTEXT_WINDOWS,
    SessionStats,
    accumulate,
    init_session,
    write_stats,
)
from twin.config.settings import MODEL_PRICING


# ── init_session ────────────────────────────────────────────────


class TestInitSession:
    def test_creates_session_stats(self):
        stats = init_session(ModelTier.SONNET)
        assert isinstance(stats, SessionStats)

    def test_model_value_matches_tier(self):
        stats = init_session(ModelTier.HAIKU)
        assert stats.model == ModelTier.HAIKU.value

    def test_initial_token_counts_are_zero(self):
        stats = init_session(ModelTier.SONNET)
        assert stats.total_input_tokens == 0
        assert stats.total_output_tokens == 0

    def test_initial_cost_is_zero(self):
        stats = init_session(ModelTier.SONNET)
        assert stats.total_cost_usd == 0.0

    def test_initial_turns_is_zero(self):
        stats = init_session(ModelTier.SONNET)
        assert stats.turns == 0

    def test_session_id_is_unique(self):
        s1 = init_session(ModelTier.SONNET)
        s2 = init_session(ModelTier.SONNET)
        assert s1.session_id != s2.session_id

    def test_initial_tool_reconciliation_fields(self):
        """New: tool_reconciliation starts with all-zero counters and empty mismatches."""
        stats = init_session(ModelTier.SONNET)
        tr = stats.tool_reconciliation
        assert tr["intended"] == 0
        assert tr["executed"] == 0
        assert tr["failed"] == 0
        assert tr["truncated"] == 0
        assert tr["mismatches"] == []

    def test_initial_context_transparency_fields(self):
        """New: context_transparency starts with zero counts and empty segment list."""
        stats = init_session(ModelTier.SONNET)
        ct = stats.context_transparency
        assert ct["interface_turns_visible"] == 0
        assert ct["model_context_segments"] == []
        assert ct["estimated_tokens_not_visible_in_interface"] == 0


# ── accumulate ──────────────────────────────────────────────────


def _make_response(input_tokens: int = 100, output_tokens: int = 50) -> SimpleNamespace:
    return SimpleNamespace(
        usage=SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens)
    )


class TestAccumulate:
    def test_alert_thresholds_match_message_keys(self):
        assert ALERT_THRESHOLDS == tuple(sorted(ALERT_MESSAGES))

    def test_adds_input_tokens(self):
        stats = init_session(ModelTier.SONNET)
        accumulate(stats, _make_response(input_tokens=200, output_tokens=0), ModelTier.SONNET)
        assert stats.total_input_tokens == 200

    def test_adds_output_tokens(self):
        stats = init_session(ModelTier.SONNET)
        accumulate(stats, _make_response(input_tokens=0, output_tokens=75), ModelTier.SONNET)
        assert stats.total_output_tokens == 75

    def test_accumulates_across_multiple_calls(self):
        stats = init_session(ModelTier.SONNET)
        accumulate(stats, _make_response(100, 50), ModelTier.SONNET)
        accumulate(stats, _make_response(200, 100), ModelTier.SONNET)
        assert stats.total_input_tokens == 300
        assert stats.total_output_tokens == 150

    def test_calculates_cost(self):
        stats = init_session(ModelTier.SONNET)
        accumulate(stats, _make_response(1_000_000, 0), ModelTier.SONNET)
        pricing = MODEL_PRICING[ModelTier.SONNET.value]
        expected_cost = pricing["input"]  # 1M input tokens
        assert abs(stats.total_cost_usd - expected_cost) < 0.001

    def test_returns_empty_list_when_no_threshold_crossed(self):
        stats = init_session(ModelTier.SONNET)
        alerts = accumulate(stats, _make_response(10, 5), ModelTier.SONNET)
        assert alerts == []

    def test_emits_alert_when_threshold_crossed(self):
        stats = init_session(ModelTier.HAIKU)
        context_window = CONTEXT_WINDOWS[ModelTier.HAIKU]
        # Push just past the first threshold (25%)
        tokens_needed = int(context_window * 0.25) + 1
        alerts = accumulate(
            stats,
            _make_response(tokens_needed, 0),
            ModelTier.HAIKU,
        )
        assert len(alerts) >= 1
        assert any("25" in a for a in alerts)

    def test_does_not_repeat_already_alerted_threshold(self):
        stats = init_session(ModelTier.HAIKU)
        context_window = CONTEXT_WINDOWS[ModelTier.HAIKU]
        tokens_needed = int(context_window * 0.25) + 1

        # First call crosses 25%
        accumulate(stats, _make_response(tokens_needed, 0), ModelTier.HAIKU)
        # Second call — same threshold should NOT fire again
        alerts2 = accumulate(stats, _make_response(10, 0), ModelTier.HAIKU)
        assert not any("25" in a for a in alerts2)

    def test_handles_missing_usage_gracefully(self):
        stats = init_session(ModelTier.SONNET)
        response_without_usage = SimpleNamespace()  # no .usage attribute
        alerts = accumulate(stats, response_without_usage, ModelTier.SONNET)
        assert alerts == []
        assert stats.total_input_tokens == 0

    def test_emits_correct_alert_message_for_25_percent(self):
        stats = init_session(ModelTier.HAIKU)
        context_window = CONTEXT_WINDOWS[ModelTier.HAIKU]
        tokens_needed = int(context_window * 0.25) + 1
        alerts = accumulate(stats, _make_response(tokens_needed, 0), ModelTier.HAIKU)
        assert ALERT_MESSAGES[25] in alerts

    def test_emits_correct_alert_message_for_50_percent(self):
        stats = init_session(ModelTier.HAIKU)
        context_window = CONTEXT_WINDOWS[ModelTier.HAIKU]
        tokens_needed = int(context_window * 0.50) + 1
        alerts = accumulate(stats, _make_response(tokens_needed, 0), ModelTier.HAIKU)
        assert ALERT_MESSAGES[50] in alerts

    def test_emits_correct_alert_message_for_75_percent(self):
        stats = init_session(ModelTier.HAIKU)
        context_window = CONTEXT_WINDOWS[ModelTier.HAIKU]
        tokens_needed = int(context_window * 0.75) + 1
        alerts = accumulate(stats, _make_response(tokens_needed, 0), ModelTier.HAIKU)
        assert ALERT_MESSAGES[75] in alerts

    def test_percent_used_is_cumulative_across_calls(self):
        """Threshold alerts must be based on cumulative token usage so that sessions
        with many small calls still trigger alerts as the session grows."""
        stats = init_session(ModelTier.HAIKU)
        context_window = CONTEXT_WINDOWS[ModelTier.HAIKU]

        # Each call is small — 5% of the context window
        small_call = int(context_window * 0.05)

        # After 5 calls the cumulative total exceeds 25%; alert should fire
        for _ in range(4):
            alerts = accumulate(stats, _make_response(small_call, 0), ModelTier.HAIKU)
            assert alerts == [], "No alert expected before 25% is reached"

        # 5th call pushes cumulative past 25%
        alerts = accumulate(stats, _make_response(small_call, 0), ModelTier.HAIKU)
        assert ALERT_MESSAGES[25] in alerts, "25% alert must fire when cumulative total crosses threshold"


# ── write_stats ─────────────────────────────────────────────────


class TestWriteStats:
    def test_writes_valid_json(self, tmp_path: Path):
        stats = init_session(ModelTier.SONNET)
        stats.total_input_tokens = 500
        stats.total_output_tokens = 250
        stats.turns = 3

        out_file = tmp_path / "session_stats.json"
        import twin.agent.session_stats as ss_module
        with patch.object(ss_module, "SESSION_STATS_PATH", out_file):
            with patch.object(ss_module, "SCRATCH_DIR", tmp_path):
                write_stats(stats, ModelTier.SONNET)

        assert out_file.exists()
        payload = json.loads(out_file.read_text(encoding="utf-8"))
        assert payload["total_input_tokens"] == 500
        assert payload["total_output_tokens"] == 250
        assert payload["turns"] == 3
        assert "session_id" in payload
        assert "percent_used" in payload

    def test_percent_used_is_cumulative(self, tmp_path: Path):
        """write_stats() percent_used must reflect cumulative session token usage
        so that session_stats.json accurately reports overall context consumption."""
        stats = init_session(ModelTier.SONNET)
        # Cumulative usage: 500k input + 100k output = 600k / 1M = 60%
        stats.total_input_tokens = 500_000
        stats.total_output_tokens = 100_000

        out_file = tmp_path / "session_stats.json"
        import twin.agent.session_stats as ss_module
        with patch.object(ss_module, "SESSION_STATS_PATH", out_file):
            with patch.object(ss_module, "SCRATCH_DIR", tmp_path):
                write_stats(stats, ModelTier.SONNET)

        payload = json.loads(out_file.read_text(encoding="utf-8"))
        # (500_000 + 100_000) / 1_000_000 * 100 = 60.0%
        assert payload["percent_used"] == pytest.approx(60.0, abs=0.1)

    def test_is_non_fatal_on_io_error(self, tmp_path: Path):
        """write_stats() must never raise even when the path is invalid."""
        stats = init_session(ModelTier.SONNET)

        # Point at a path that cannot be created (file used as directory)
        bad_dir = tmp_path / "not_a_dir.txt"
        bad_dir.write_text("I am a file, not a dir", encoding="utf-8")
        bad_path = bad_dir / "session_stats.json"

        import twin.agent.session_stats as ss_module
        with patch.object(ss_module, "SESSION_STATS_PATH", bad_path):
            with patch.object(ss_module, "SCRATCH_DIR", bad_dir):
                write_stats(stats, ModelTier.SONNET)  # Must not raise

    def test_includes_tool_reconciliation_in_output(self, tmp_path: Path):
        """New: tool_reconciliation must appear in the serialised JSON."""
        stats = init_session(ModelTier.SONNET)
        stats.tool_reconciliation["intended"] = 3
        stats.tool_reconciliation["executed"] = 2
        stats.tool_reconciliation["failed"] = 1
        stats.tool_reconciliation["truncated"] = 1
        stats.tool_reconciliation["mismatches"].append(
            {"tool": "tavily_search", "turn": 2, "issue": "truncated"}
        )

        out_file = tmp_path / "session_stats.json"
        import twin.agent.session_stats as ss_module
        with patch.object(ss_module, "SESSION_STATS_PATH", out_file):
            with patch.object(ss_module, "SCRATCH_DIR", tmp_path):
                write_stats(stats, ModelTier.SONNET)

        payload = json.loads(out_file.read_text(encoding="utf-8"))
        tr = payload["tool_reconciliation"]
        assert tr["intended"] == 3
        assert tr["executed"] == 2
        assert tr["failed"] == 1
        assert tr["truncated"] == 1
        assert len(tr["mismatches"]) == 1
        assert tr["mismatches"][0]["tool"] == "tavily_search"

    def test_includes_context_transparency_in_output(self, tmp_path: Path):
        """New: context_transparency must appear in the serialised JSON."""
        stats = init_session(ModelTier.SONNET)
        stats.context_transparency["interface_turns_visible"] = 4
        stats.context_transparency["model_context_segments"] = [
            "system_prompt_identity", "memory_files", "conversation_history"
        ]
        stats.context_transparency["estimated_tokens_not_visible_in_interface"] = 18500

        out_file = tmp_path / "session_stats.json"
        import twin.agent.session_stats as ss_module
        with patch.object(ss_module, "SESSION_STATS_PATH", out_file):
            with patch.object(ss_module, "SCRATCH_DIR", tmp_path):
                write_stats(stats, ModelTier.SONNET)

        payload = json.loads(out_file.read_text(encoding="utf-8"))
        ct = payload["context_transparency"]
        assert ct["interface_turns_visible"] == 4
        assert "memory_files" in ct["model_context_segments"]
        assert ct["estimated_tokens_not_visible_in_interface"] == 18500
