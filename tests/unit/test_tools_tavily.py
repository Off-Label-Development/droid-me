"""Unit tests for twin.agent.tools_tavily.

All Tavily API calls are mocked — no real API key required.
"""

from unittest.mock import MagicMock, patch

import pytest

import twin.agent.tools_tavily as tavily_module
from twin.agent.tools_tavily import tavily_extract, tavily_search


# ── _get_client ──────────────────────────────────────────────────


class TestGetClient:
    def test_raises_when_api_key_missing(self, monkeypatch):
        monkeypatch.setattr(tavily_module, "TAVILY_API_KEY", "")
        # Reset singleton so _get_client creates a new one
        tavily_module._client = None
        with pytest.raises(ValueError, match="TAVILY_API_KEY"):
            tavily_module._get_client()

    def test_creates_client_with_api_key(self, monkeypatch):
        monkeypatch.setattr(tavily_module, "TAVILY_API_KEY", "test-key")
        tavily_module._client = None
        with patch("twin.agent.tools_tavily.TavilyClient") as mock_cls:
            tavily_module._get_client()
        mock_cls.assert_called_once_with(api_key="test-key")


# ── tavily_search ────────────────────────────────────────────────


@pytest.fixture
def mock_tavily_client():
    client = MagicMock()
    client.search.return_value = {
        "answer": "The answer is 42.",
        "results": [
            {
                "title": "Test Result",
                "url": "https://example.com",
                "content": "Some content here",
                "score": 0.95,
            }
        ],
    }
    return client


class TestTavilySearch:
    def test_returns_formatted_results(self, mock_tavily_client):
        with patch.object(tavily_module, "_client", mock_tavily_client):
            result = tavily_search("test query")

        assert "The answer is 42" in result
        assert "Test Result" in result
        assert "example.com" in result

    def test_handles_search_exception(self, mock_tavily_client):
        mock_tavily_client.search.side_effect = RuntimeError("API limit exceeded")
        with patch.object(tavily_module, "_client", mock_tavily_client):
            result = tavily_search("bad query")

        assert "Tavily search error" in result
        assert "API limit exceeded" in result

    def test_handles_no_answer(self, mock_tavily_client):
        mock_tavily_client.search.return_value = {
            "answer": None,
            "results": [
                {"title": "Result", "url": "https://test.com", "content": "Text", "score": 0.8}
            ],
        }
        with patch.object(tavily_module, "_client", mock_tavily_client):
            result = tavily_search("query", include_answer=True)

        assert "Result" in result

    def test_handles_empty_results(self, mock_tavily_client):
        mock_tavily_client.search.return_value = {"answer": None, "results": []}
        with patch.object(tavily_module, "_client", mock_tavily_client):
            result = tavily_search("query")

        assert "No results found" in result

    def test_passes_time_range_when_specified(self, mock_tavily_client):
        with patch.object(tavily_module, "_client", mock_tavily_client):
            tavily_search("query", time_range="week")

        call_kwargs = mock_tavily_client.search.call_args.kwargs
        assert call_kwargs.get("time_range") == "week"

    def test_passes_include_domains_when_specified(self, mock_tavily_client):
        with patch.object(tavily_module, "_client", mock_tavily_client):
            tavily_search("query", include_domains=["example.com"])

        call_kwargs = mock_tavily_client.search.call_args.kwargs
        assert call_kwargs.get("include_domains") == ["example.com"]

    def test_passes_none_optional_params_through(self, mock_tavily_client):
        with patch.object(tavily_module, "_client", mock_tavily_client):
            tavily_search("query")

        call_kwargs = mock_tavily_client.search.call_args.kwargs
        assert "time_range" in call_kwargs
        assert call_kwargs.get("time_range") is None
        assert "include_domains" in call_kwargs
        assert call_kwargs.get("include_domains") is None
        assert "exclude_domains" in call_kwargs
        assert call_kwargs.get("exclude_domains") is None


# ── tavily_extract ───────────────────────────────────────────────


@pytest.fixture
def mock_tavily_extract_client():
    client = MagicMock()
    client.extract.return_value = {
        "results": [
            {"url": "https://example.com", "raw_content": "Full page content here."}
        ],
        "failed_results": [],
    }
    return client


class TestTavilyExtract:
    def test_returns_extracted_content(self, mock_tavily_extract_client):
        with patch.object(tavily_module, "_client", mock_tavily_extract_client):
            result = tavily_extract(["https://example.com"])

        assert "example.com" in result
        assert "Full page content here" in result

    def test_rejects_more_than_20_urls(self):
        urls = [f"https://example{i}.com" for i in range(21)]
        result = tavily_extract(urls)
        assert "Maximum 20 URLs" in result

    def test_handles_extract_exception(self, mock_tavily_extract_client):
        mock_tavily_extract_client.extract.side_effect = RuntimeError("timeout")
        with patch.object(tavily_module, "_client", mock_tavily_extract_client):
            result = tavily_extract(["https://example.com"])

        assert "Tavily extract error" in result
        assert "timeout" in result

    def test_truncates_long_content(self, mock_tavily_extract_client):
        long_content = "x" * 5000
        mock_tavily_extract_client.extract.return_value = {
            "results": [{"url": "https://example.com", "raw_content": long_content}],
            "failed_results": [],
        }
        with patch.object(tavily_module, "_client", mock_tavily_extract_client):
            result = tavily_extract(["https://example.com"])

        assert "[truncated]" in result

    def test_reports_failed_results(self, mock_tavily_extract_client):
        mock_tavily_extract_client.extract.return_value = {
            "results": [],
            "failed_results": ["https://failed.com"],
        }
        with patch.object(tavily_module, "_client", mock_tavily_extract_client):
            result = tavily_extract(["https://failed.com"])

        assert "Failed to extract" in result
        assert "failed.com" in result

    def test_returns_no_content_when_empty(self, mock_tavily_extract_client):
        mock_tavily_extract_client.extract.return_value = {
            "results": [],
            "failed_results": [],
        }
        with patch.object(tavily_module, "_client", mock_tavily_extract_client):
            result = tavily_extract(["https://example.com"])

        assert "No content extracted" in result
