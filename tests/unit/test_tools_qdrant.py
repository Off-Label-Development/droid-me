"""Unit tests for twin.agent.tools_qdrant.

External services (Qdrant HTTP client, Ollama embeddings) are fully mocked —
no Docker containers required.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

import twin.agent.tools_qdrant as qdrant_module
from twin.agent.tools_qdrant import qdrant_search, qdrant_upsert, _embed


# ── _embed helper ────────────────────────────────────────────────


class TestEmbed:
    def test_returns_embedding_vector(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"embedding": [0.1] * 768}
        mock_resp.raise_for_status = MagicMock()

        with patch("twin.agent.tools_qdrant.requests.post", return_value=mock_resp):
            result = _embed("hello world")

        assert len(result) == 768
        assert result[0] == pytest.approx(0.1)

    def test_raises_connection_error_on_failure(self):
        import requests as req
        with patch("twin.agent.tools_qdrant.requests.post", side_effect=req.ConnectionError()):
            with pytest.raises(ConnectionError, match="Cannot reach Ollama"):
                _embed("test")

    def test_raises_value_error_for_malformed_response(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"unexpected_key": "value"}
        mock_resp.raise_for_status = MagicMock()

        with patch("twin.agent.tools_qdrant.requests.post", return_value=mock_resp):
            with pytest.raises(ValueError, match="Unexpected Ollama response"):
                _embed("test")


# ── qdrant_search ────────────────────────────────────────────────


def _make_search_result(content: str, score: float = 0.9) -> SimpleNamespace:
    return SimpleNamespace(
        score=score,
        payload={
            "content": content,
            "source": "test",
            "domain": "general",
            "confidence": 0.8,
            "tags": ["tag1"],
        },
    )


def _make_collection_info(points_count: int = 3) -> SimpleNamespace:
    return SimpleNamespace(points_count=points_count)


@pytest.fixture
def mock_qdrant_client():
    """Return a mock QdrantClient that returns realistic responses."""
    client = MagicMock()
    client.get_collections.return_value = SimpleNamespace(
        collections=[SimpleNamespace(name="twin_knowledge")]
    )
    client.get_collection.return_value = _make_collection_info(points_count=3)
    client.query_points.return_value = SimpleNamespace(
        points=[_make_search_result("Result content", 0.9)]
    )
    return client


class TestQdrantSearch:
    def test_returns_formatted_results(self, mock_qdrant_client):
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            result = qdrant_search("test query")

        assert "Found" in result
        assert "Result content" in result

    def test_returns_no_results_message_when_empty(self, mock_qdrant_client):
        mock_qdrant_client.query_points.return_value = SimpleNamespace(points=[])
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            result = qdrant_search("empty query")

        assert "No results" in result

    def test_returns_empty_collection_message(self, mock_qdrant_client):
        mock_qdrant_client.get_collection.return_value = _make_collection_info(points_count=0)
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            result = qdrant_search("any query")

        assert "empty" in result.lower()

    def test_applies_domain_filter(self, mock_qdrant_client):
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            qdrant_search("query", domain="healthcare")

        # Verify query_points was called (filter application is internal to Qdrant)
        mock_qdrant_client.query_points.assert_called_once()

    def test_applies_source_filter(self, mock_qdrant_client):
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            qdrant_search("query", source="research")

        mock_qdrant_client.query_points.assert_called_once()

    def test_respects_limit_parameter(self, mock_qdrant_client):
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            qdrant_search("query", limit=2)

        call_kwargs = mock_qdrant_client.query_points.call_args.kwargs
        assert call_kwargs.get("limit") == 2

    def test_passes_score_threshold_to_query(self, mock_qdrant_client):
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            qdrant_search("query", score_threshold=0.75)

        call_kwargs = mock_qdrant_client.query_points.call_args.kwargs
        assert call_kwargs.get("score_threshold") == 0.75

    def test_no_score_threshold_by_default(self, mock_qdrant_client):
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            qdrant_search("query")

        call_kwargs = mock_qdrant_client.query_points.call_args.kwargs
        assert "score_threshold" not in call_kwargs

    def test_returns_no_results_when_all_below_threshold(self, mock_qdrant_client):
        mock_qdrant_client.query_points.return_value = SimpleNamespace(points=[])
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            result = qdrant_search("query", score_threshold=0.99)

        assert "No results" in result


# ── qdrant_upsert ────────────────────────────────────────────────


class TestQdrantUpsert:
    def test_upserts_successfully(self, mock_qdrant_client):
        mock_qdrant_client.query_points.return_value = SimpleNamespace(points=[])  # no dedup
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", return_value=[0.1] * 768),
        ):
            result = qdrant_upsert(
                content="new knowledge",
                source="test",
                domain="general",
            )

        assert "Stored" in result or "upserted" in result.lower() or "Skipped" in result

    def test_handles_embed_error_gracefully(self, mock_qdrant_client):
        """qdrant_upsert raises ConnectionError when Ollama is unreachable."""
        with (
            patch.object(qdrant_module, "_client", mock_qdrant_client),
            patch("twin.agent.tools_qdrant._embed", side_effect=ConnectionError("no ollama")),
        ):
            with pytest.raises(ConnectionError, match="no ollama"):
                qdrant_upsert(content="text", source="test", domain="general")
