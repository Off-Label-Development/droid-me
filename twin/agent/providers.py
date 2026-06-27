"""Provider abstraction for Spike 3 model quality eval.

Defines a generic interface for completing prompts across different model
providers (Anthropic, HuggingFace, Ollama). All providers are interchangeable
at the eval runner level — no provider-specific logic leaks into the runner.

Framework migration seam: this module is intentionally decoupled from
ModelClient (dispatcher.py) so it can be used in the eval runner without
pulling in the full agent stack.
"""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import httpx

import anthropic as anthropic_sdk


# ── Response model ─────────────────────────────────────────────


@dataclass
class ModelResponse:
    """Uniform response container for all providers.

    Attributes:
        model_id:       Identifier of the model that produced the response.
        prompt_id:      Caller-assigned prompt label (e.g. "P01"). Providers may leave
                        this blank; runners can record prompt IDs separately.
        response_text:  Raw text returned by the model.
        latency_ms:     Wall-clock time for the call in milliseconds.
        tokens_used:    Total tokens consumed (input + output), if available.
        error:          Error message string if the call failed, else None.
    """

    model_id: str
    prompt_id: str
    response_text: str
    latency_ms: float
    tokens_used: Optional[int] = None
    error: Optional[str] = None


# ── Base interface ─────────────────────────────────────────────


class ModelProvider(ABC):
    """Generic provider interface — all concrete providers implement this."""

    @abstractmethod
    def complete(self, system_prompt: str, user_message: str) -> ModelResponse:
        """Send a single-turn completion request.

        Args:
            system_prompt: Instructions that frame the assistant's persona.
            user_message:  The user turn to respond to.

        Returns:
            ModelResponse with the result or error details.
        """
        ...

    @property
    @abstractmethod
    def model_id(self) -> str:
        """Unique identifier for this provider + model combination."""
        ...


# ── Concrete providers ─────────────────────────────────────────


class AnthropicProvider(ModelProvider):
    """Provider backed by the Anthropic Messages API.

    Args:
        model:   Anthropic model string (e.g. "claude-sonnet-4-6").
        api_key: Anthropic API key. Falls back to ANTHROPIC_API_KEY env var.
    """

    def __init__(self, model: str = "claude-sonnet-4-6", api_key: str = "") -> None:
        self._model = model
        self._client = anthropic_sdk.Anthropic(api_key=api_key or None)

    @property
    def model_id(self) -> str:
        return self._model

    def complete(self, system_prompt: str, user_message: str) -> ModelResponse:
        """Call the Anthropic Messages API and return a normalised response."""
        start = time.monotonic()
        try:
            msg = self._client.messages.create(
                model=self._model,
                max_tokens=1024,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}],
            )
            return ModelResponse(
                model_id=self._model,
                prompt_id="",
                response_text=msg.content[0].text,
                latency_ms=(time.monotonic() - start) * 1000,
                tokens_used=msg.usage.input_tokens + msg.usage.output_tokens,
            )
        except Exception as exc:
            return ModelResponse(
                model_id=self._model,
                prompt_id="",
                response_text="",
                latency_ms=(time.monotonic() - start) * 1000,
                error=str(exc),
            )


class HuggingFaceProvider(ModelProvider):
    """Provider backed by the HuggingFace Inference API (chat_completion).

    Requires ``huggingface_hub>=1.0`` installed.

    Args:
        model:   HuggingFace model ID (e.g. "Qwen/Qwen2.5-72B-Instruct").
        api_key: HuggingFace API token.
    """

    def __init__(self, model: str, api_key: str = "") -> None:
        try:
            from huggingface_hub import InferenceClient  # deferred import — optional dep
        except ImportError as exc:
            raise ImportError(
                "huggingface_hub is required for HuggingFaceProvider. "
                "Install it with: pip install huggingface_hub>=1.0.0"
            ) from exc

        self._model = model
        self._client = InferenceClient(model=model, token=api_key or None)

    @property
    def model_id(self) -> str:
        return self._model

    def complete(self, system_prompt: str, user_message: str) -> ModelResponse:
        """Call the HuggingFace Inference chat-completion endpoint."""
        start = time.monotonic()
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ]
            result = self._client.chat_completion(messages=messages, max_tokens=1024)
            return ModelResponse(
                model_id=self._model,
                prompt_id="",
                response_text=result.choices[0].message.content,
                latency_ms=(time.monotonic() - start) * 1000,
            )
        except Exception as exc:
            return ModelResponse(
                model_id=self._model,
                prompt_id="",
                response_text="",
                latency_ms=(time.monotonic() - start) * 1000,
                error=str(exc),
            )


class OllamaProvider(ModelProvider):
    """Provider backed by an Ollama-compatible /api/chat endpoint.

    Args:
        model:    Ollama model tag (e.g. "llama3.3:70b").
        base_url: Base URL for the Ollama server (default: http://localhost:11434).
        api_key:  Optional bearer token for authenticated Ollama endpoints.
    """

    def __init__(
        self,
        model: str = "llama3.3:70b",
        base_url: str = "http://localhost:11434",
        api_key: str = "",
    ) -> None:
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key

    @property
    def model_id(self) -> str:
        return f"ollama/{self._model}"

    def complete(self, system_prompt: str, user_message: str) -> ModelResponse:
        """POST to the Ollama /api/chat endpoint (non-streaming)."""
        start = time.monotonic()
        try:
            payload = {
                "model": self._model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "stream": False,
            }
            headers = {"Authorization": "Bearer " + self._api_key} if self._api_key else None
            r = httpx.post(
                f"{self._base_url}/api/chat",
                json=payload,
                headers=headers,
                timeout=120,
            )
            r.raise_for_status()
            return ModelResponse(
                model_id=self.model_id,
                prompt_id="",
                response_text=r.json()["message"]["content"],
                latency_ms=(time.monotonic() - start) * 1000,
            )
        except Exception as exc:
            return ModelResponse(
                model_id=self.model_id,
                prompt_id="",
                response_text="",
                latency_ms=(time.monotonic() - start) * 1000,
                error=str(exc),
            )
