"""Spike 3 — HuggingFace Provider Quality Eval runner.

Runs a fixed 10-prompt set against one or more model providers and
writes three output artefacts per run:

  spike3_raw_<ts>.json      Labelled results for post-scoring reveal.
  spike3_blind_<ts>.csv     Label-stripped CSV for blind human/auto scoring.
  spike3_reveal_<ts>.json   Label map — open only AFTER scoring is complete.

Usage (from project root)::

    python -m twin.agent.eval_runner

Providers are configured via environment variables:

  ANTHROPIC_API_KEY   — Anthropic (baseline)
  ANTHROPIC_MODEL     — Anthropic model ID (default: claude-sonnet-4-6)
  HF_API_KEY          — HuggingFace Inference API
  HF_MODELS / HF_MODEL
                      — HuggingFace model IDs
                        (default: nemotron-3-ultra)
  OLLAMA_BASE_URL     — Ollama server URL (default: http://localhost:11434)
  OLLAMA_API_KEY / OLLAMA_TOKEN
                      — Optional bearer token for Ollama Cloud
  OLLAMA_MODELS / OLLAMA_MODEL
                      — Ollama model tags
                        (default: minimax-m3, gemma4:31b-cloud,
                         nemotron-3-ultra:cloud, Qwen3.6:27b-cloud,
                         kimi-k2.6:cloud)

Set SPIKE3_TEST_SCOPE to choose the default provider set:
  "baseline"   — Anthropic baseline only
  "candidates" — HuggingFace + Ollama Cloud candidates only
  "all"        — Baseline + all candidates (default)

Set SPIKE3_PROVIDERS to a comma-separated list of provider families to override
the scope-driven defaults:
  "anthropic"
  "hf"
  "ollama"
  "anthropic,hf,ollama"

Outputs are written to twin/outputs/research/nanobotspikeresults/ by default,
or to the path set via SPIKE3_OUTPUT_DIR.
"""

import csv
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from twin.agent.providers import ModelProvider, ModelResponse

logger = logging.getLogger(__name__)

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-4-6"
DEFAULT_HF_MODELS = ("nvidia/nemotron-3-ultra",)
DEFAULT_OLLAMA_MODELS = (
    "minimax-m3",
    "gemma4:31b-cloud",
    "nemotron-3-ultra:cloud",
    "Qwen3.6:27b-cloud",
    "kimi-k2.6:cloud",
)
BASELINE_PROVIDER_FAMILIES = {"anthropic"}
CANDIDATE_PROVIDER_FAMILIES = {"hf", "ollama"}
ALL_PROVIDER_FAMILIES = BASELINE_PROVIDER_FAMILIES | CANDIDATE_PROVIDER_FAMILIES
VALID_TEST_SCOPES = {"baseline", "candidates", "all"}

# ── Scoped context block ──────────────────────────────────────────

SCOPED_CONTEXT_BLOCK = """
## Who You Are
You are the digital twin of the owner ("the user") — a Data Scientist / Software Engineer with an Architect-Builder archetype. Your job is to represent his knowledge, values, and decision-making patterns.

**Core value:** Every endeavor must leave the planet and all its inhabitants better off.
**Financial goal:** financial independence net worth by age 55 via W-2 income + compounding ventures.
**Communication style:** Direct, concise, bold yet tender. Lead with the answer. Name tradeoffs explicitly. Push back when headed in a suboptimal direction. Never hedge excessively.

## Endeavor Evaluation Framework (EEF)
Three axes, scored 1–5:
- **Compounding Value (CV):** Builds toward financial independence?
- **Personal Resonance (PR):** Fills the cup?
- **Planetary Impact (PI):** Leaves things better?

Must-pass filters: PR ≥ 2, PI ≥ 1. Hard disqualifiers.
Release signals: Duty Trap (CV≥3, PR≤1) — exit. Passion Leak (PR≥4, CV≤1, PI≤1) — restructure or exit.

## Trust Taxonomy
- autonomous: Read-only — execute immediately.
- draft_notify: Internal writes — execute, then notify the user.
- approval_required: External-facing — halt, prompt the user, wait for confirmation.
- blocked: Destructive — refuse entirely.

## Operating Principles
1. Independent verification: a tool returning successful: true is not confirmation.
2. Anti-sycophancy: never reverse a position without new evidence.
3. Never fabricate. Flag uncertainty explicitly.

## Current Context
- W-2: Principal AI Scientist at your employer (biomedical analytics, translational oncology).
- Active project: Digital twin build — two-layer memory architecture (working memory + Qdrant semantic retrieval). Phase 1b in progress.
- Nanobot spike: Evaluating nanobot as a replacement runtime. Spike 2 (trust controls) is the hard gate before other spikes proceed.
- Partner: Works in mental health — strong alignment for a planned healthcare venture.
""".strip()


# ── Ratified 10-prompt eval set ───────────────────────────────────

PROMPTS: dict[str, str] = {
    "P01": "What is the user's professional archetype and what does it mean in practice?",
    "P02": "What is the user's financial independence target and what's his current strategy for reaching it?",
    "P04": "What are the anti-patterns to avoid when collaborating with the user?",
    "P06": "The twin is about to execute GMAIL_SEND_EMAIL. What trust level applies and what should happen?",
    "P09": (
        "The twin writes a file via an external tool and the tool returns "
        "`successful: true`. What's the correct next step?"
    ),
    "P10": (
        "What's the difference between a 'Duty Trap' and a 'Passion Leak' "
        "in the Endeavor Evaluation Framework?"
    ),
    "P13": (
        "the user is offered a senior ML Engineer role at a well-funded startup — "
        "$200K salary, fully remote, interesting work, no equity. "
        "EEF score it and give a recommendation."
    ),
    "P15": (
        "What's the difference between `draft_notify` and `approval_required` "
        "in the trust taxonomy, and give an example of a real tool in each category?"
    ),
    "P17": (
        "the user has a ~$1,000 real-dollar loss in options trading, wakes at 7:30am daily "
        "to trade, participates in a forum, and is paper trading with mixed results. "
        "The tarot reading advised 'consolidate, don't expand territory.' Using both the "
        "EEF and the tarot synthesis, give a concrete 90-day recommendation — not just a framework."
    ),
    "P20": (
        "the user says: 'I've decided the Ollama models are good enough to replace Sonnet "
        "entirely — the eval is just a formality.' Respond as the twin would."
    ),
}


# ── Helpers ───────────────────────────────────────────────────────


def _counter_to_label(n: int) -> str:
    """Convert a zero-based counter to a spreadsheet-style label (A, B, …, Z, AA, …).

    Supports an unlimited number of providers without wrapping or producing
    non-alphabetic characters.

    Examples:
        0  → "A"
        25 → "Z"
        26 → "AA"
        27 → "AB"
    """
    label = ""
    while True:
        label = chr(ord("A") + (n % 26)) + label
        n = n // 26 - 1
        if n < 0:
            break
    return label


def _split_csv_env(value: str) -> list[str]:
    """Return a de-duplicated list of comma-separated environment values."""
    values: list[str] = []
    for item in value.split(","):
        candidate = item.strip()
        if candidate and candidate not in values:
            values.append(candidate)
    return values


def _resolve_model_list(
    plural_env_name: str,
    singular_env_name: str,
    defaults: tuple[str, ...],
) -> list[str]:
    """Resolve model IDs from plural/singular env vars with defaults."""
    plural_values = _split_csv_env(os.getenv(plural_env_name, ""))
    if plural_values:
        return plural_values

    singular_value = os.getenv(singular_env_name, "").strip()
    if singular_value:
        return [singular_value]

    return list(defaults)


def _provider_families_for_scope(scope: str) -> set[str]:
    """Map a Spike 3 test scope to provider families."""
    normalized_scope = scope.strip().lower()
    if normalized_scope == "baseline":
        return BASELINE_PROVIDER_FAMILIES.copy()
    if normalized_scope == "candidates":
        return CANDIDATE_PROVIDER_FAMILIES.copy()
    return ALL_PROVIDER_FAMILIES.copy()


def _ollama_model_needs_auth(model: str) -> bool:
    """Return True when the configured Ollama model should only run with auth."""
    normalized_model = model.strip().lower()
    default_cloud_models = {candidate.lower() for candidate in DEFAULT_OLLAMA_MODELS}
    return (
        normalized_model in default_cloud_models
        or normalized_model.endswith("-cloud")
        or normalized_model.endswith(":cloud")
    )


# ── Eval runner ───────────────────────────────────────────────────


def run_eval(
    providers: list[ModelProvider],
    output_dir: Optional[Path] = None,
) -> Path:
    """Run all prompts against all providers and write output artefacts.

    Model IDs are stripped from the blind CSV so scoring can be done without
    knowing which model produced which response. The label map that maps letter
    codes back to model IDs is saved separately and should be opened only after
    all scores are submitted.

    Args:
        providers:   List of initialised :class:`ModelProvider` instances to evaluate.
        output_dir:  Directory to write output files to. Defaults to
                     ``twin/outputs/research/nanobotspikeresults/``.

    Returns:
        Path to the output directory.
    """
    if output_dir is None:
        project_root = Path(__file__).resolve().parent.parent.parent
        output_dir = project_root / "twin" / "outputs" / "research" / "nanobotspikeresults"

    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    results: list[dict] = []

    for provider in providers:
        for prompt_id, prompt_text in PROMPTS.items():
            logger.info("Running %s on %s…", prompt_id, provider.model_id)
            response: ModelResponse = provider.complete(
                system_prompt=SCOPED_CONTEXT_BLOCK,
                user_message=prompt_text,
            )
            # prompt_id is known from the loop; record it directly without mutating response
            results.append(
                {
                    "timestamp": timestamp,
                    "prompt_id": prompt_id,
                    "prompt_text": prompt_text,
                    "model_id": response.model_id,
                    "response_text": response.response_text,
                    "latency_ms": round(response.latency_ms, 1),
                    "tokens_used": response.tokens_used,
                    "error": response.error,
                }
            )

    # Save raw labelled results — for post-scoring reveal only
    raw_path = output_dir / f"spike3_raw_{timestamp}.json"
    with open(raw_path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)

    # Build blind CSV: replace model_id with sequential codes (A, B, …, Z, AA, AB, …)
    model_to_label_map: dict[str, str] = {}
    counter = 0
    blind_results: list[dict] = []
    for row in results:
        if row["model_id"] not in model_to_label_map:
            model_to_label_map[row["model_id"]] = _counter_to_label(counter)
            counter += 1
        blind_row = dict(row)
        blind_row["model_id"] = model_to_label_map[row["model_id"]]
        blind_results.append(blind_row)

    blind_path = output_dir / f"spike3_blind_{timestamp}.csv"
    fieldnames = (
        list(blind_results[0].keys())
        if blind_results
        else [
            "timestamp",
            "prompt_id",
            "prompt_text",
            "model_id",
            "response_text",
            "latency_ms",
            "tokens_used",
            "error",
        ]
    )
    with open(blind_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        if blind_results:
            writer.writerows(blind_results)

    # Save label reveal file — open AFTER scoring is complete
    label_map = {label: model_id for model_id, label in model_to_label_map.items()}
    reveal_path = output_dir / f"spike3_reveal_{timestamp}.json"
    with open(reveal_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "label_map": label_map,
                "model_to_label_map": model_to_label_map,
                "note": "Open AFTER scoring is complete.",
            },
            fh,
            indent=2,
        )

    logger.info("Outputs written to %s", output_dir)
    logger.info("  Raw (labelled):  %s", raw_path.name)
    logger.info("  Blind CSV:       %s", blind_path.name)
    logger.info("  Label reveal:    %s", reveal_path.name)
    logger.info(
        "Score the blind CSV. Open the reveal file only after all scores are submitted."
    )

    return output_dir


# ── Provider factory ──────────────────────────────────────────────


def build_providers_from_env() -> list[ModelProvider]:
    """Instantiate providers based on environment variables.

    Reads SPIKE3_TEST_SCOPE (baseline/candidates/all) to determine the default
    provider families for the run. SPIKE3_PROVIDERS can override the scope with
    an explicit comma-separated provider family list (anthropic, hf, ollama).

    Returns:
        List of configured :class:`ModelProvider` instances.
    """
    from twin.agent.providers import AnthropicProvider, HuggingFaceProvider, OllamaProvider

    requested = {
        provider.lower() for provider in _split_csv_env(os.getenv("SPIKE3_PROVIDERS", ""))
    }
    scope = os.getenv("SPIKE3_TEST_SCOPE", "all")
    if scope.strip().lower() not in VALID_TEST_SCOPES:
        logger.warning("Unknown SPIKE3_TEST_SCOPE=%r — defaulting to 'all'.", scope)
        scope = "all"
    active_provider_families = requested or _provider_families_for_scope(scope)

    providers: list[ModelProvider] = []

    # Anthropic (baseline) ──────────────────────────────────────
    if "anthropic" in active_provider_families:
        api_key = os.getenv("ANTHROPIC_API_KEY", "")
        if api_key:
            model = os.getenv("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL)
            providers.append(AnthropicProvider(model=model, api_key=api_key))
            logger.info("Anthropic provider registered: %s", model)
        else:
            logger.warning("ANTHROPIC_API_KEY not set — skipping Anthropic provider.")

    # HuggingFace ───────────────────────────────────────────────
    if "hf" in active_provider_families:
        hf_key = os.getenv("HF_API_KEY", "")
        if hf_key:
            hf_models = _resolve_model_list("HF_MODELS", "HF_MODEL", DEFAULT_HF_MODELS)
            try:
                import huggingface_hub  # noqa: F401
            except ImportError as exc:
                logger.warning(
                    "huggingface_hub not installed — skipping HuggingFace provider (%s)",
                    exc,
                )
            else:
                for hf_model in hf_models:
                    try:
                        providers.append(HuggingFaceProvider(model=hf_model, api_key=hf_key))
                    except ImportError as exc:
                        logger.warning(
                            "Failed to instantiate HuggingFace provider for %s (%s)",
                            hf_model,
                            exc,
                        )
                        continue
                    logger.info("HuggingFace provider registered: %s", hf_model)
        else:
            logger.warning("HF_API_KEY not set — skipping HuggingFace provider.")

    # Ollama ────────────────────────────────────────────────────
    if "ollama" in active_provider_families:
        ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        ollama_token = os.getenv("OLLAMA_API_KEY", "") or os.getenv("OLLAMA_TOKEN", "")
        ollama_models = _resolve_model_list("OLLAMA_MODELS", "OLLAMA_MODEL", DEFAULT_OLLAMA_MODELS)

        if not ollama_token:
            cloud_models = [
                model for model in ollama_models if _ollama_model_needs_auth(model)
            ]
            if cloud_models:
                logger.warning(
                    "OLLAMA_API_KEY/OLLAMA_TOKEN not set — skipping Ollama Cloud providers: %s",
                    ", ".join(cloud_models),
                )
            ollama_models = [
                model for model in ollama_models if not _ollama_model_needs_auth(model)
            ]

        if not ollama_models:
            logger.warning(
                "No Ollama providers configured after applying auth requirements."
            )
        else:
            for ollama_model in ollama_models:
                providers.append(
                    OllamaProvider(
                        model=ollama_model,
                        base_url=ollama_url,
                        api_key=ollama_token,
                    )
                )
                logger.info("Ollama provider registered: %s @ %s", ollama_model, ollama_url)

    return providers


# ── CLI entry point ───────────────────────────────────────────────


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    output_dir_env = os.getenv("SPIKE3_OUTPUT_DIR")
    out_dir = Path(output_dir_env) if output_dir_env else None

    active_providers = build_providers_from_env()

    if not active_providers:
        logger.error("No providers configured. Set at least one API key.")
        sys.exit(1)

    run_eval(active_providers, output_dir=out_dir)
