"""Unit tests for twin.agent.utils.

Covers:
- format_user_message() produces a timestamped string
- format_user_message() uses the correct UTC timezone
- format_user_message() accepts a custom format string
"""

import re
from datetime import datetime, timezone

import pytest

from twin.agent.utils import format_user_message


class TestFormatUserMessage:
    def test_returns_string(self):
        result = format_user_message("hello")
        assert isinstance(result, str)

    def test_contains_original_text(self):
        text = "What's the weather today?"
        result = format_user_message(text)
        assert text in result

    def test_contains_utc_marker(self):
        result = format_user_message("test")
        assert "UTC" in result

    def test_timestamp_is_bracketed(self):
        result = format_user_message("test")
        # Should be of the form "[YYYY:MM:DD:HH:MM:SS.ffffff UTC] text"
        assert result.startswith("[")
        assert "]" in result

    def test_default_format_matches_pattern(self):
        result = format_user_message("test")
        # Pattern: [YYYY:MM:DD:HH:MM:SS.ffffff UTC] <text>
        pattern = r"^\[\d{4}:\d{2}:\d{2}:\d{2}:\d{2}:\d{2}\.\d+ UTC\] .+"
        assert re.match(pattern, result), f"Unexpected format: {result!r}"

    def test_custom_format_string(self):
        result = format_user_message("hello", format_str="%Y-%m-%d")
        # Should contain a date-like string and the message
        assert "hello" in result
        assert re.search(r"\d{4}-\d{2}-\d{2}", result)

    def test_empty_text(self):
        result = format_user_message("")
        assert result.endswith("] ")

    def test_timestamp_is_recent(self):
        before = datetime.now(timezone.utc)
        result = format_user_message("timing test")
        after = datetime.now(timezone.utc)

        # Parse the year from the result to sanity-check the clock
        year_match = re.search(r"\[(\d{4}):", result)
        assert year_match is not None
        assert int(year_match.group(1)) == before.year
