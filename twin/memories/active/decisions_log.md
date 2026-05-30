# Decisions Log

*Recent decisions (past 2 weeks). Older decisions archived in `/twin/memories/archive/`*

---

## 2026-05-29 — Nanobot pivot reframed: fastest path to a shorter to-do list
- **Trigger:** Analysis of full task queue against a nanobot-live assumption (2026-05-29 session)
- **Finding:** A successful nanobot pivot eliminates ~40-50% of the current active task queue outright
- **Obsoleted by nanobot:**
  - All Composio-dependent tasks (tool instantiation, key cycling, re-auth, multi-account research)
  - droid-me-specific architecture work (provider abstraction layer, spellcheck layer, Telegram message continuation detection, troubleshooting docs)
  - Phase 1b surface expansions (Drive writes, Calendar search) — covered by nanobot's native MCP support
- **Made trivial by nanobot:**
  - GitHub Issues push (3 queued) — working GitHub MCP = config problem, not code problem
  - Stale repo sweep — machine-speed with working tools
  - offlabel.dev deployment — unblocks immediately with GitHub write capability
  - Multi-account email — nanobot supports multiple account configs natively
- **Unaffected:** EEF v0.2, founder vocabulary, runbooks, product concepts, lifestyle practices, Qdrant memory cleanup
- **Decision:** Nanobot pivot is not "evaluate an alternative" — it is the fastest path to a dramatically simpler, more capable system. Treat it accordingly.
- **Revised spike list for nanobot evaluation:**
  1. Qdrant MCP bridge (existing spike)
  2. Trust controls via lifecycle hooks (existing spike)
  3. HuggingFace provider config (new — added 2026-05-29; research at `/twin/outputs/research/2026-05-29_huggingface_provider_abstraction.md`)
  4. Direct GitHub API (PyGitHub or `gh` CLI) — existing spike, now also the Composio replacement
- **Nanobot spike trigger:** Composio recovery OR direct GitHub API replacement — whichever comes first. offlabel.dev is NOT a prerequisite.
- **If all 4 spikes pass:** Execute pivot immediately. Do not build provider abstraction in droid-me.
- **If spikes fail:** Reassess — but the task queue reduction analysis still stands as the target state.

## 2026-05-29 — HuggingFace provider integration: defer to nanobot spike
- **Decision:** Do not build provider abstraction layer in droid-me. Add HF provider config test to nanobot spike instead.
- **Rationale:** HF Inference API is fully OpenAI-compatible (base_url swap + HF token); nanobot already supports 11 providers natively including HF. Building it in droid-me = redundant work against a runtime under evaluation for replacement.
- **Research:** `/twin/outputs/research/2026-05-29_huggingface_provider_abstraction.md`
- **Candidate models for nanobot spike:** Llama-3.3-70B-Instruct, Qwen2.5-72B-Instruct

## 2026-05-26 — Composio demoted: prototyping accelerant, not production dependency
- **Decision:** Composio appropriate for prototyping only. Any Phase 2 architecture with Composio in the critical path is unacceptable.
- **Target architecture:** GitHub → PyGitHub/`gh` CLI; Gmail/Calendar → direct Google API with OAuth; MCP layer → self-owned (nanobot candidate)
- **Phase 2 principle:** No critical-path vendor dependency without a tested fallback.

## 2026-05-23 — Phase 1b assessment: nanobot pivot trigger clarified
- **Finding:** No Phase 1b backlog items are blockers — all incremental surface-area, not capability gaps
- **Decision:** Pull nanobot spikes forward as soon as Composio recovers OR direct GitHub API replacement lands — whichever comes first. offlabel.dev is NOT a prerequisite.
- **Sequence:** Composio recovery/GitHub API replacement → run nanobot spikes → go/no-go on pivot
