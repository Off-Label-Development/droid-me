# Current Projects

## Digital Twin — Phase 1b (Active)
- **Status:** Phase 1a complete ✅, Phase 1b in progress
- **Done when:** Stable, travel-tested, model routing live
- **Travel deadline:** Apr 17 ✅ Met

**Phase 1a completed milestones:**
- ✅ Week 1-2: Core agent + MCP tools (Qdrant, Filesystem, Tavily, Composio)
- ✅ Two-layer memory architecture operational
- ✅ All 6 MCP tools validated
- ✅ Composio authenticated (GitHub + Gmail)
- ✅ Week 3: Telegram integration complete (2026-03-28)
- ✅ Tier 1 (persistent server, Tailscale, Docker restart, error handling) — Apr 8
- ✅ 5 workflow patterns validated, 15+ edge cases — Apr 17
- ✅ GitHub Issue #1: `/model` command merged — May 23

**Phase 1b in progress:**
- ✅ Context usage tracking — built (~May 2026), testing incomplete (see observability note below)
- ✅ Tool use tracking — built (~May 2026), testing incomplete (see observability note below)
- 🔧 **offlabel.dev testing & deployment** — Active, currently blocked (May 2026)
  - History: May 16-22 build session surfaced Composio write reliability issues (see interaction_patterns.md)
  - Status: Blocked pending Composio MCP recovery
- 🔧 **Nanobot integration spikes** — READY TO EXECUTE (2026-06-01)
  - All planning complete. 4 spikes defined. Zero executed.
  - **Research artifacts:** `/twin/outputs/research/nanobotspikeresults/`
    - `rollout_plan_original.md` — full staged rollout plan (Stage 0–4)
    - `rollout_plan_critique_and_revisions.md` — cross-examination, revised stage sequence, open decisions
    - `spike2_trust_controls_criteria.md` — 7 binary pass/fail criteria, pre-written (Spike 2 is hard gate)
    - `spike3_hf_eval_prompt_candidates.md` — 20 prompt candidates, recommended 10-prompt set, rubric
  - **Sequence:** Stage 0 pre-flight → Stage 1 smoke test → Stage 2a Spike 2 (gate) → Stage 2b Spikes 1/3/4 → Stage 3 Go/No-Go → Stage 3.5 rollback drill → Stage 4 containerize
  - See task_queue.md for full checklist

**Observability / Transparency Tooling (built ~May 2026, testing incomplete):**
- `scratch/session_stats.json` — live per-session stats: tokens, cost, tool calls, reconciliation, % context used
- `scratch/context_snapshot_N.json` — per-turn context breakdown by segment (system, memory, history, tool results)
- `scratch/delta_report_<session_id>.json` — full message visibility map; what's hidden from the interface vs. visible
- **Gap:** Twin cannot query this data mid-session as a tool — that's what the `/context` GitHub Issue addresses
- **Testing:** Confirmed functional 2026-05-25; full test suite pending Composio recovery

**Phase 1b done-when:**
1. Transparency/observability fixes complete
2. offlabel.dev resolved and deployed
3. Nanobot spikes executed → go/no-go decision
4. Phase 1b declared complete → Phase 2 planning begins

## offlabel.dev
- **Status:** 🔧 Active — testing and deployment in progress (May 2026)
- **Blocker:** Composio MCP outage (security incident, May 24); Composio write reliability issues also present (May 16-22)
  - Composio `successful: true` not authoritative for write ops (see interaction_patterns.md)
- **Next:** Composio recovery → re-auth → verify MCP → resolve deployment → validate live site

## Great Learning — AI Agents Course
- **Status:** In progress
- **Completed:** Section 1 (LLM Fundamentals, RAG), Section 2 (Architecture and Single Agents)
- **Current:** Section 3 (Advanced AI Solutions in Business)

## Publication Tree Research
- **Status:** ✅ COMPLETE (2026-03-30)
- **Result:** 32+ publications cataloged (2010-2026)
- **Files:** `/twin/outputs/research/publication_tree/`

## Alpaca Trading Platform Critical Review
- **Status:** ✅ COMPLETE (2026-03-31)
- **Result:** Original research graded D — critical recommendation: test Schwab developer API first
- **Files:** `/twin/outputs/research/2026-03-31_alpaca_critical_review/`
