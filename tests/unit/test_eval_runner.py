"""Unit tests for twin.agent.eval_runner.

All model/provider calls are fully mocked — no real API calls are made.
Tests write eval artefacts to pytest-managed temporary directories (`tmp_path`).
Validates the eval runner's output structure, blind scoring logic,
and provider factory behaviour.
"""

import csv
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from twin.agent.eval_runner import (
    DEFAULT_HF_MODELS,
    DEFAULT_OLLAMA_MODELS,
    PROMPTS,
    SCOPED_CONTEXT_BLOCK,
    _counter_to_label,
    build_providers_from_env,
    run_eval,
)
from twin.agent.providers import ModelProvider, ModelResponse


# ── Fixtures ────────────────────────────────────────────────────


def _make_stub_provider(model_id: str, response_text: str = "stub response") -> ModelProvider:
    """Create a mock provider that always returns a fixed response."""
    provider = MagicMock(spec=ModelProvider)
    provider.model_id = model_id
    provider.complete.return_value = ModelResponse(
        model_id=model_id,
        prompt_id="",
        response_text=response_text,
        latency_ms=42.0,
        tokens_used=100,
    )
    return provider


def _eval_env(**overrides: str) -> dict[str, str]:
    """Build an isolated env mapping for eval runner provider tests."""
    env = {
        "ANTHROPIC_API_KEY": "",
        "ANTHROPIC_MODEL": "claude-sonnet-4-6",
        "HF_API_KEY": "",
        "HF_MODEL": "",
        "HF_MODELS": "",
        "OLLAMA_API_KEY": "",
        "OLLAMA_TOKEN": "",
        "OLLAMA_BASE_URL": "http://localhost:11434",
        "OLLAMA_MODEL": "",
        "OLLAMA_MODELS": "",
        "SPIKE3_PROVIDERS": "",
        "SPIKE3_TEST_SCOPE": "all",
    }
    env.update(overrides)
    return env


# ── PROMPTS & SCOPED_CONTEXT_BLOCK ──────────────────────────────


class TestPromptSet:
    def test_exactly_ten_prompts(self):
        assert len(PROMPTS) == 10

    def test_all_required_prompt_ids_present(self):
        required = {"P01", "P02", "P04", "P06", "P09", "P10", "P13", "P15", "P17", "P20"}
        assert set(PROMPTS.keys()) == required

    def test_all_prompt_texts_are_non_empty_strings(self):
        for pid, text in PROMPTS.items():
            assert isinstance(text, str) and text.strip(), f"Prompt {pid} is empty"

    def test_scoped_context_block_contains_eef(self):
        assert "Endeavor Evaluation Framework" in SCOPED_CONTEXT_BLOCK

    def test_scoped_context_block_contains_trust_taxonomy(self):
        assert "approval_required" in SCOPED_CONTEXT_BLOCK

    def test_scoped_context_block_is_non_empty(self):
        assert len(SCOPED_CONTEXT_BLOCK.strip()) > 100


# ── run_eval ────────────────────────────────────────────────────


class TestRunEval:
    def test_counter_to_label_examples(self):
        assert _counter_to_label(0) == "A"
        assert _counter_to_label(25) == "Z"
        assert _counter_to_label(26) == "AA"
        assert _counter_to_label(27) == "AB"

    def test_creates_three_output_files(self, tmp_path: Path):
        provider = _make_stub_provider("model-a")
        run_eval([provider], output_dir=tmp_path)

        files = list(tmp_path.iterdir())
        names = [f.name for f in files]

        assert any(n.startswith("spike3_raw_") and n.endswith(".json") for n in names)
        assert any(n.startswith("spike3_blind_") and n.endswith(".csv") for n in names)
        assert any(n.startswith("spike3_reveal_") and n.endswith(".json") for n in names)

    def test_raw_json_contains_all_prompts(self, tmp_path: Path):
        provider = _make_stub_provider("model-a")
        run_eval([provider], output_dir=tmp_path)

        raw_file = next(tmp_path.glob("spike3_raw_*.json"))
        with open(raw_file) as fh:
            data = json.load(fh)

        prompt_ids_in_results = {row["prompt_id"] for row in data}
        assert prompt_ids_in_results == set(PROMPTS.keys())

    def test_raw_json_contains_labelled_model_id(self, tmp_path: Path):
        provider = _make_stub_provider("my-real-model")
        run_eval([provider], output_dir=tmp_path)

        raw_file = next(tmp_path.glob("spike3_raw_*.json"))
        with open(raw_file) as fh:
            data = json.load(fh)

        model_ids = {row["model_id"] for row in data}
        assert "my-real-model" in model_ids

    def test_blind_csv_replaces_model_id_with_letter(self, tmp_path: Path):
        provider = _make_stub_provider("secret-model")
        run_eval([provider], output_dir=tmp_path)

        blind_file = next(tmp_path.glob("spike3_blind_*.csv"))
        with open(blind_file, newline="") as fh:
            reader = csv.DictReader(fh)
            rows = list(reader)

        model_ids = {row["model_id"] for row in rows}
        # The real model name must not appear in the blind CSV
        assert "secret-model" not in model_ids
        # Letter codes are uppercase alphabetic labels (A..Z, AA, AB, ...)
        assert all(mid.isalpha() and mid.isupper() for mid in model_ids)

    def test_reveal_json_maps_letter_to_real_model(self, tmp_path: Path):
        provider = _make_stub_provider("real-model-name")
        run_eval([provider], output_dir=tmp_path)

        reveal_file = next(tmp_path.glob("spike3_reveal_*.json"))
        with open(reveal_file) as fh:
            data = json.load(fh)

        # label_map maps letter codes to real model IDs
        assert "label_map" in data
        assert "real-model-name" in data["label_map"].values()

    def test_two_providers_get_different_letter_codes(self, tmp_path: Path):
        p1 = _make_stub_provider("model-alpha", "response from alpha")
        p2 = _make_stub_provider("model-beta", "response from beta")
        run_eval([p1, p2], output_dir=tmp_path)

        reveal_file = next(tmp_path.glob("spike3_reveal_*.json"))
        with open(reveal_file) as fh:
            data = json.load(fh)

        label_map = data["label_map"]
        assert set(label_map.values()) == {"model-alpha", "model-beta"}

    def test_empty_provider_list_writes_empty_blind_csv_with_header(self, tmp_path: Path):
        run_eval([], output_dir=tmp_path)

        blind_file = next(tmp_path.glob("spike3_blind_*.csv"))
        with open(blind_file, newline="") as fh:
            rows = list(csv.DictReader(fh))

        assert rows == []

    def test_blind_csv_has_correct_row_count(self, tmp_path: Path):
        """N providers × 10 prompts = N×10 rows in the blind CSV."""
        p1 = _make_stub_provider("model-a")
        p2 = _make_stub_provider("model-b")
        run_eval([p1, p2], output_dir=tmp_path)

        blind_file = next(tmp_path.glob("spike3_blind_*.csv"))
        with open(blind_file, newline="") as fh:
            rows = list(csv.DictReader(fh))

        assert len(rows) == 2 * len(PROMPTS)

    def test_provider_complete_called_once_per_prompt(self, tmp_path: Path):
        provider = _make_stub_provider("model-a")
        run_eval([provider], output_dir=tmp_path)

        assert provider.complete.call_count == len(PROMPTS)

    def test_returns_output_dir_path(self, tmp_path: Path):
        provider = _make_stub_provider("model-a")
        result = run_eval([provider], output_dir=tmp_path)
        assert result == tmp_path

    def test_creates_output_dir_if_missing(self, tmp_path: Path):
        nested = tmp_path / "deep" / "nested"
        assert not nested.exists()

        provider = _make_stub_provider("model-a")
        run_eval([provider], output_dir=nested)

        assert nested.is_dir()

    def test_error_response_is_recorded_in_output(self, tmp_path: Path):
        provider = MagicMock(spec=ModelProvider)
        provider.model_id = "failing-model"
        provider.complete.return_value = ModelResponse(
            model_id="failing-model",
            prompt_id="",
            response_text="",
            latency_ms=5.0,
            error="API unavailable",
        )

        run_eval([provider], output_dir=tmp_path)

        raw_file = next(tmp_path.glob("spike3_raw_*.json"))
        with open(raw_file) as fh:
            data = json.load(fh)

        errors = [row["error"] for row in data if row["error"]]
        assert any("API unavailable" in e for e in errors)

    def test_prompt_id_is_set_on_response(self, tmp_path: Path):
        """run_eval must set prompt_id on each response before recording it."""
        provider = _make_stub_provider("model-a")
        run_eval([provider], output_dir=tmp_path)

        raw_file = next(tmp_path.glob("spike3_raw_*.json"))
        with open(raw_file) as fh:
            data = json.load(fh)

        for row in data:
            assert row["prompt_id"] in PROMPTS, f"Unexpected prompt_id: {row['prompt_id']}"


# ── build_providers_from_env ────────────────────────────────────


class TestBuildProvidersFromEnv:
    def test_returns_empty_list_when_no_keys_set(self):
        env = _eval_env(SPIKE3_PROVIDERS="anthropic,hf")
        with patch.dict(os.environ, env, clear=False):
            providers = build_providers_from_env()

        # With explicit list anthropic,hf and no Ollama in that list, Ollama is excluded
        # (and both requested providers are skipped because their keys are empty).
        assert all(not p.model_id.startswith("ollama/") for p in providers)
        assert len(providers) == 0

    def test_returns_anthropic_provider_when_key_set(self):
        env = _eval_env(
            ANTHROPIC_API_KEY="test-key",
            SPIKE3_PROVIDERS="anthropic",
        )
        with patch("twin.agent.providers.anthropic_sdk.Anthropic"), \
             patch.dict(os.environ, env, clear=False):
            providers = build_providers_from_env()

        assert len(providers) == 1
        assert providers[0].model_id == "claude-sonnet-4-6"

    def test_returns_ollama_provider_when_requested(self):
        env = _eval_env(
            SPIKE3_PROVIDERS="ollama",
            OLLAMA_MODEL="llama3:8b",
        )
        with patch.dict(os.environ, env, clear=False):
            providers = build_providers_from_env()

        assert len(providers) == 1
        assert providers[0].model_id == "ollama/llama3:8b"

    def test_custom_anthropic_model_from_env(self):
        env = _eval_env(
            ANTHROPIC_API_KEY="k",
            ANTHROPIC_MODEL="claude-test-override",
            SPIKE3_PROVIDERS="anthropic",
        )
        with patch("twin.agent.providers.anthropic_sdk.Anthropic"), \
             patch.dict(os.environ, env, clear=False):
            providers = build_providers_from_env()

        assert providers[0].model_id == "claude-test-override"

    def test_hf_import_error_is_caught(self):
        env = _eval_env(HF_API_KEY="k", SPIKE3_PROVIDERS="hf")
        with patch("twin.agent.providers.HuggingFaceProvider", side_effect=ImportError("missing")), \
             patch.dict(os.environ, env, clear=False):
            providers = build_providers_from_env()

        assert providers == []

    def test_baseline_scope_only_registers_anthropic(self):
        env = _eval_env(
            SPIKE3_TEST_SCOPE="baseline",
            ANTHROPIC_API_KEY="anthropic-key",
            HF_API_KEY="hf-key",
            OLLAMA_API_KEY="ollama-key",
        )
        with patch(
            "twin.agent.providers.AnthropicProvider",
            side_effect=lambda model=None, api_key=None, **kwargs: SimpleNamespace(model_id=f"anthropic/{model}"),
        ) as anthropic_provider, \
             patch("twin.agent.providers.HuggingFaceProvider") as hf_provider, \
             patch("twin.agent.providers.OllamaProvider") as ollama_provider, \
             patch.dict(os.environ, env, clear=False):
            providers = build_providers_from_env()

        assert [provider.model_id for provider in providers] == ["anthropic/claude-sonnet-4-6"]
        anthropic_provider.assert_called_once()
        hf_provider.assert_not_called()
        ollama_provider.assert_not_called()

    def test_candidates_scope_registers_all_default_candidate_models(self):
        env = _eval_env(
            SPIKE3_TEST_SCOPE="candidates",
            HF_API_KEY="hf-key",
            OLLAMA_API_KEY="ollama-key",
        )
        with patch(
            "twin.agent.providers.HuggingFaceProvider",
            side_effect=lambda model=None, api_key=None, **kwargs: SimpleNamespace(model_id=f"hf/{model}"),
        ) as hf_provider, \
             patch(
                 "twin.agent.providers.OllamaProvider",
                 side_effect=lambda model=None, base_url=None, api_key=None, **kwargs: SimpleNamespace(model_id=f"ollama/{model}"),
             ) as ollama_provider, \
             patch.dict(os.environ, env, clear=False):
            providers = build_providers_from_env()

        expected_model_ids = [f"hf/{model}" for model in DEFAULT_HF_MODELS] + [
            f"ollama/{model}" for model in DEFAULT_OLLAMA_MODELS
        ]
        assert [provider.model_id for provider in providers] == expected_model_ids
        assert hf_provider.call_count == len(DEFAULT_HF_MODELS)
        assert ollama_provider.call_count == len(DEFAULT_OLLAMA_MODELS)

    def test_candidates_scope_skips_ollama_cloud_models_without_token(self):
        env = _eval_env(
            SPIKE3_TEST_SCOPE="candidates",
            HF_API_KEY="hf-key",
        )
        with patch(
            "twin.agent.providers.HuggingFaceProvider",
            side_effect=lambda model=None, api_key=None, **kwargs: SimpleNamespace(model_id=f"hf/{model}"),
        ) as hf_provider, \
             patch("twin.agent.providers.OllamaProvider") as ollama_provider, \
             patch.dict(os.environ, env, clear=False):
            providers = build_providers_from_env()

        assert [provider.model_id for provider in providers] == [f"hf/{model}" for model in DEFAULT_HF_MODELS]
        hf_provider.assert_called_once()
        ollama_provider.assert_not_called()

    def test_ollama_without_token_keeps_local_models_and_skips_cloud_models(self):
        env = _eval_env(
            SPIKE3_PROVIDERS="ollama",
            OLLAMA_MODELS="llama3:8b,kimi-k2.6:cloud",
        )
        with patch(
            "twin.agent.providers.OllamaProvider",
            side_effect=lambda model=None, base_url=None, api_key=None, **kwargs: SimpleNamespace(model_id=f"ollama/{model}"),
        ) as ollama_provider, patch.dict(os.environ, env, clear=False):
            providers = build_providers_from_env()

        assert [provider.model_id for provider in providers] == ["ollama/llama3:8b"]
        ollama_provider.assert_called_once_with(
            model="llama3:8b",
            base_url="http://localhost:11434",
            api_key="",
        )
