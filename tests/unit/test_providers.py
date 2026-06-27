"""Unit tests for twin.agent.providers.

All tests are fully mocked — no real API calls are made.
Validates the normalised ModelResponse contract for each provider.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from twin.agent.providers import (
    AnthropicProvider,
    ModelResponse,
    OllamaProvider,
)


# ── ModelResponse ──────────────────────────────────────────────


class TestModelResponse:
    def test_default_optional_fields_are_none(self):
        r = ModelResponse(
            model_id="test-model",
            prompt_id="P01",
            response_text="hello",
            latency_ms=42.0,
        )
        assert r.tokens_used is None
        assert r.error is None

    def test_fields_set_correctly(self):
        r = ModelResponse(
            model_id="my-model",
            prompt_id="P02",
            response_text="some text",
            latency_ms=123.4,
            tokens_used=500,
            error=None,
        )
        assert r.model_id == "my-model"
        assert r.prompt_id == "P02"
        assert r.response_text == "some text"
        assert r.latency_ms == 123.4
        assert r.tokens_used == 500

    def test_error_field_can_be_set(self):
        r = ModelResponse(
            model_id="bad-model",
            prompt_id="P03",
            response_text="",
            latency_ms=5.0,
            error="Connection timeout",
        )
        assert r.error == "Connection timeout"
        assert r.response_text == ""


# ── AnthropicProvider ──────────────────────────────────────────


class TestAnthropicProvider:
    def _make_provider(self) -> AnthropicProvider:
        with patch("twin.agent.providers.anthropic_sdk.Anthropic"):
            return AnthropicProvider(model="claude-test-1", api_key="test-key")

    def test_model_id_returns_model_string(self):
        provider = self._make_provider()
        assert provider.model_id == "claude-test-1"

    def test_complete_returns_model_response_on_success(self):
        fake_msg = SimpleNamespace(
            content=[SimpleNamespace(text="I am the twin.")],
            usage=SimpleNamespace(input_tokens=100, output_tokens=50),
        )
        with patch("twin.agent.providers.anthropic_sdk.Anthropic") as MockAnthropic:
            instance = MockAnthropic.return_value
            instance.messages.create.return_value = fake_msg

            provider = AnthropicProvider(model="claude-test-1", api_key="k")
            result = provider.complete(system_prompt="sys", user_message="hi")

        assert isinstance(result, ModelResponse)
        assert result.response_text == "I am the twin."
        assert result.tokens_used == 150
        assert result.error is None
        assert result.latency_ms >= 0

    def test_complete_returns_error_response_on_exception(self):
        with patch("twin.agent.providers.anthropic_sdk.Anthropic") as MockAnthropic:
            instance = MockAnthropic.return_value
            instance.messages.create.side_effect = RuntimeError("API down")

            provider = AnthropicProvider(model="claude-test-1", api_key="k")
            result = provider.complete(system_prompt="sys", user_message="hi")

        assert result.error == "API down"
        assert result.response_text == ""
        assert result.tokens_used is None

    def test_complete_prompt_id_is_empty_string(self):
        """Caller is responsible for setting prompt_id — provider leaves it empty."""
        fake_msg = SimpleNamespace(
            content=[SimpleNamespace(text="ok")],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )
        with patch("twin.agent.providers.anthropic_sdk.Anthropic") as MockAnthropic:
            MockAnthropic.return_value.messages.create.return_value = fake_msg

            provider = AnthropicProvider(model="m", api_key="k")
            result = provider.complete("sys", "user")

        assert result.prompt_id == ""

    def test_complete_sets_model_id_from_provider(self):
        fake_msg = SimpleNamespace(
            content=[SimpleNamespace(text="ok")],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )
        with patch("twin.agent.providers.anthropic_sdk.Anthropic") as MockAnthropic:
            MockAnthropic.return_value.messages.create.return_value = fake_msg

            provider = AnthropicProvider(model="claude-test-model", api_key="k")
            result = provider.complete("sys", "user")

        assert result.model_id == "claude-test-model"


# ── HuggingFaceProvider ────────────────────────────────────────


class TestHuggingFaceProvider:
    def test_model_id_returns_model_string(self):
        with patch("twin.agent.providers.HuggingFaceProvider.__init__", return_value=None):
            from twin.agent.providers import HuggingFaceProvider

            provider = HuggingFaceProvider.__new__(HuggingFaceProvider)
            provider._model = "Qwen/Qwen2.5-72B-Instruct"
            assert provider.model_id == "Qwen/Qwen2.5-72B-Instruct"

    def test_complete_returns_model_response_on_success(self):
        fake_choice = SimpleNamespace(message=SimpleNamespace(content="HF reply"))
        fake_result = SimpleNamespace(choices=[fake_choice])

        mock_client = MagicMock()
        mock_client.chat_completion.return_value = fake_result

        with patch.dict("sys.modules", {"huggingface_hub": MagicMock(InferenceClient=MagicMock(return_value=mock_client))}):
            from importlib import reload
            import twin.agent.providers as prov_module
            reload(prov_module)
            from twin.agent.providers import HuggingFaceProvider as HFP

            provider = HFP.__new__(HFP)
            provider._model = "test-hf-model"
            provider._client = mock_client

            result = provider.complete(system_prompt="sys", user_message="user")

        assert result.response_text == "HF reply"
        assert result.error is None
        assert result.model_id == "test-hf-model"

    def test_complete_returns_error_on_exception(self):
        mock_client = MagicMock()
        mock_client.chat_completion.side_effect = RuntimeError("HF server error")

        from twin.agent.providers import HuggingFaceProvider as HFP

        provider = HFP.__new__(HFP)
        provider._model = "test-hf-model"
        provider._client = mock_client

        result = provider.complete(system_prompt="sys", user_message="user")

        assert result.error == "HF server error"
        assert result.response_text == ""


# ── OllamaProvider ─────────────────────────────────────────────


class TestOllamaProvider:
    def test_model_id_includes_ollama_prefix(self):
        provider = OllamaProvider(model="llama3:8b")
        assert provider.model_id == "ollama/llama3:8b"

    def test_model_id_uses_default_model(self):
        provider = OllamaProvider()
        assert provider.model_id == "ollama/llama3.3:70b"

    def test_complete_returns_model_response_on_success(self, respx_mock=None):
        import httpx

        fake_response_data = {"message": {"content": "Ollama reply"}}
        with patch("twin.agent.providers.httpx.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.raise_for_status.return_value = None
            mock_resp.json.return_value = fake_response_data
            mock_post.return_value = mock_resp

            provider = OllamaProvider(model="llama3:8b", base_url="http://localhost:11434")
            result = provider.complete(system_prompt="sys", user_message="hi")

        assert result.response_text == "Ollama reply"
        assert result.error is None
        assert result.model_id == "ollama/llama3:8b"

    def test_complete_posts_to_correct_url(self):
        fake_response_data = {"message": {"content": "ok"}}
        with patch("twin.agent.providers.httpx.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.raise_for_status.return_value = None
            mock_resp.json.return_value = fake_response_data
            mock_post.return_value = mock_resp

            provider = OllamaProvider(model="gemma:7b", base_url="http://custom:11434")
            provider.complete("sys", "hi")

        call_args = mock_post.call_args
        assert call_args[0][0] == "http://custom:11434/api/chat"

    def test_complete_sends_non_streaming_payload(self):
        fake_response_data = {"message": {"content": "ok"}}
        with patch("twin.agent.providers.httpx.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.raise_for_status.return_value = None
            mock_resp.json.return_value = fake_response_data
            mock_post.return_value = mock_resp

            provider = OllamaProvider(model="llama3:8b")
            provider.complete("system text", "user text")

        payload = mock_post.call_args.kwargs["json"]
        assert payload["stream"] is False
        assert payload["messages"][0] == {"role": "system", "content": "system text"}
        assert payload["messages"][1] == {"role": "user", "content": "user text"}

    def test_complete_returns_error_on_http_error(self):
        import httpx

        with patch("twin.agent.providers.httpx.post") as mock_post:
            mock_post.side_effect = httpx.ConnectError("connection refused")

            provider = OllamaProvider(model="llama3:8b")
            result = provider.complete("sys", "hi")

        assert result.error is not None
        assert "connection refused" in result.error.lower()
        assert result.response_text == ""

    def test_base_url_trailing_slash_is_stripped(self):
        """Trailing slash on base_url must not produce a double-slash in the URL."""
        fake_response_data = {"message": {"content": "ok"}}
        with patch("twin.agent.providers.httpx.post") as mock_post:
            mock_resp = MagicMock()
            mock_resp.raise_for_status.return_value = None
            mock_resp.json.return_value = fake_response_data
            mock_post.return_value = mock_resp

            provider = OllamaProvider(model="llama3:8b", base_url="http://localhost:11434/")
            provider.complete("sys", "hi")

        url = mock_post.call_args[0][0]
        assert "//" not in url.replace("http://", "").replace("https://", "")
