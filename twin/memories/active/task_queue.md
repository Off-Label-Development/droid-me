# Task Queue

## Active Development (May 2026)

### 🚨 Composio Security Incident — MONITOR & RESPOND (2026-05-24)
- ✅ GitHub OAuth/PATs audited — clean (2026-05-25)
- [ ] **Re-authorize GitHub in Composio** once dashboard recovers — needed to unblock stale repo sweep
- [ ] **Sweep stale repos** — Off-Label-Development org + personal account; defer until GitHub re-auth complete
- [ ] **Deauthorize Composio entirely** once nanobot comes online — planned replacement, no need to keep live
- *Full incident details in Qdrant / session notes (2026-05-24)*

### 🔧 Composio Tool Instantiation — BLOCKED (pending Composio recovery)
- [ ] Verify MCP connection re-establishes cleanly once Composio resolves their outage
- [ ] If MCP doesn't auto-recover → investigate dispatcher.py implementation
- **Root cause:** Composio platform outage (confirmed via status page), NOT a local code issue

### 🔧 Transparency & Observability — BUILT, TESTING INCOMPLETE (2026-05-25)
- [ ] Complete end-to-end testing of session_stats.json, context snapshots, and delta reports
- [ ] **Fix `percent_used` calculation bug** — session e313c5f6 (2026-05-27) reported 5% when actual usage was 781K/1M = 78%. Draft issue at `outputs/github_issues/percent_used_bug.md` — push only if alerts regression issue doesn't resolve it as a side effect.
- **Built:** `session_stats.json`, `context_snapshot_N.json`, `delta_report_<session_id>.json` — confirmed functional 2026-05-25

### ✅ offlabel.dev — Deployment — COMPLETE (2026-06-07)
- ✅ Deployed via v0 → GitHub → Vercel pipeline (no Composio)
- ✅ Custom domain configured (Namecheap DNS → Vercel)
- ✅ Auto-deploy on push to `main` confirmed
- ✅ SSL provisioned automatically
- **Workflow documented in Qdrant** (ID: 7d8aba4a-3391-4724-a339-e1c9f1816656)

### 🔧 offlabel.dev — KOL Feedback (2026-06-07)
- [ ] Identify target KOLs for initial feedback round
- [ ] Define feedback format / questions
- [ ] Reach out and elicit responses
- [ ] Synthesize feedback → prioritize next site iteration

### 🔧 HuggingFace / Provider Abstraction — DEFERRED to nanobot spike
- Decision 2026-05-29: Do not build in droid-me. Research at `/twin/outputs/research/2026-05-29_huggingface_provider_abstraction.md`. Evaluate as part of nanobot spike instead.

### 🔧 Nanobot Integration Spikes — IN PROGRESS (2026-06-13)
**Stage 1 is next. Stages 0.1–0.5 complete.**
- **Repo:** `nano-droid` — new repo, nanobot as pip dependency (NOT a fork), venv managed by UV. Starts as spike consumer, evolves into configured runtime if go-decision lands.
- **Reference docs (read before starting any stage):**
  - Rollout plan: `/twin/outputs/research/nanobotspikeresults/rollout_plan_original.md`
  - Rollout critique & revised stage sequence: `/twin/outputs/research/nanobotspikeresults/rollout_plan_critique_and_revisions.md`
  - Spike 2 pass/fail criteria (7 criteria, pre-written): `/twin/outputs/research/nanobotspikeresults/spike2_trust_controls_criteria.md`
  - Spike 3 prompt candidates, ratified set & context block: `/twin/outputs/research/nanobotspikeresults/spike3_hf_eval_prompt_candidates.md`
- **Execution sequence (updated 2026-06-13):**
  - ✅ **Stage 0.1** — Security & architecture review (2026-06-02). Findings: polling confirmed ✅, MCP subprocess exec (no eval) ✅, hooks in-process (blast radius = daemon user — expected, Stage 4 container required) ⚠️, Pydantic config parsing ✅, built-in workspace boundary enforcement ✅, SSRF protection built in ✅. No categorical blockers.
  - ✅ **Stage 0.2** — `nano-droid` repo created (2026-06-07). nanobot installed as pip dependency via UV venv.
  - ✅ **Stage 0.3** — Workspace hygiene complete (2026-06-12).
    - ✅ venv created (UV)
    - ✅ new Anthropic key created
    - ✅ `.env` file — new key, no Composio credentials
    - ✅ Scoped GitHub PAT — fine-grained, one test repo only (Contents + Issues read/write)
  - ✅ **Stage 0.4** — Telegram test bot created (2026-06-12). New bot via @BotFather, separate token from droid-me. Token documented.
  - ✅ **Stage 0.5** — Spike 3 prompt review complete (2026-06-13).
    - ✅ Ratified 10-prompt set: P01, P02, P04, P06, P09, P10, P13, P15, P17, P20
    - ✅ Session setup: scoped context block (~340 tokens) — NOT full twin prompt, NOT bare
    - ✅ Scorer: hybrid — Nich manual for P17/P20; automated (fourth model) for D1–D4 on straightforward prompts
    - ✅ Blind scoring required — strip model labels before scoring, reveal after
    - ✅ Context block written and embedded in spike3_hf_eval_prompt_candidates.md
  - [ ] **Stage 1** — Local install + smoke test (1-2 hrs): pin Sonnet 4.5, verify basic response + one tool call. Document what actually works in `outputs/runbooks/nanobot_local_install.md` as you go.
  - [ ] **Stage 2a** — Spike 2 ONLY: trust controls (2 hrs hard cap — blowing budget = fail signal). GATE for all other spikes. Verify each criterion via independent channel (Qdrant client, second Telegram client). Log to `outputs/research/nanobotspikeresults/spike2_log.md`
  - [ ] **Stage 2b** — Spikes 1, 3, 4 (only if 2a passes, 2 hrs each):
    - Spike 1: Qdrant MCP bridge — new collection (`nanobot_spike_memory`), stratified snapshot with adversarial entries
    - Spike 3: HF eval — run ratified 10-prompt set with scoped context block, score blind, pass = HF avg ≥ 80% Sonnet 4.5
    - Spike 4: Direct GitHub API (PyGitHub or `gh` CLI) — push 3 queued issues
  - [ ] **Stage 3** — Go/No-Go decision (30 min) → document in `decisions_log.md`
  - [ ] **Stage 3.5** — Rollback drill: simulate nanobot breakage, revert to droid-me, confirm < 5 min
  - [ ] **Stage 4** — Containerize `nano-droid` (only after Go): write Stage 4 criteria BEFORE starting; Dockerfile + docker-compose alongside existing twin setup; 48-hr soak
  - [ ] **Stage 5** — Hermes harvest spike (½ day): install Hermes locally, connect to one provider + Telegram, run as daily driver ~1 week. Goal: feel the memory model, skill loop, and gateway UX firsthand; harvest design decisions for back-porting.
- **Open decisions before Stage 2b:**
  1. ~~Webhook vs. polling~~ ✅ Polling confirmed (2026-06-02)
  2. ~~Spike 3 prompt set~~ ✅ Ratified (2026-06-13): P01, P02, P04, P06, P09, P10, P13, P15, P17, P20
  3. ~~Spike 3 session setup~~ ✅ Scoped context block (2026-06-13)
  4. ~~Spike 3 scorer~~ ✅ Hybrid — manual (P17, P20) + automated D1–D4 (2026-06-13)
  5. Spike 2 Telegram verification — second Telegram client/web view ready?

---

## Backlog / Ideas

### 🧹 Qdrant Cleanup — Messaging Platform Entries (2026-06-16)
- [ ] Consolidate/remove superseded Qdrant entries on messaging platform research
- **Keep:** Canonical decision record (ID: 197c58d3-3fc8-4474-a807-86c581f45bb7) — this is the authoritative source
- **Review and remove or demote:**
  - Original platform comparison entry (stored 2026-06-16, first pass — superseded by canonical)
  - Matrix overcall correction entry (stored 2026-06-16 — content absorbed into canonical)
  - Ownership bias / architect-builder entry (stored 2026-06-16 — content absorbed into profile.md and interaction_patterns.md)
- **How:** Use Qdrant client to delete by ID once confirmed canonical record retrieves correctly
- **Verify before deleting:** Run a search on "messaging platform decision digital twin gateway" — confirm canonical record surfaces as top result

### 🔬 Research — Peter Attia, MD (added 2026-06-07)
- **Who:** Longevity physician, author of *Outlive: The Science and Art of Longevity* (2023, #1 NYT Bestseller), host of *The Peter Attia Drive* podcast, founder of *Early Medical* practice. Canadian-American, trained at Johns Hopkins (surgery), Stanford (oncology research).
- **Why:** Primary evidence-rigorous counterbalance to Sinclair. Where Sinclair leads with compelling theory and N=1 self-experimentation, Attia leads with clinical applicability, risk-adjusted evidence evaluation, and what he calls "Medicine 3.0" — proactive, personalized, prevention-first medicine.
- **Scope for research:**
  - Core framework: Medicine 3.0 (vs. Medicine 1.0/2.0) — what is it, how does it reframe longevity practice?
  - The "Four Horsemen" of chronic disease (heart disease, cancer, neurodegenerative disease, metabolic dysfunction) — Attia's primary targets
  - His evidence stance on NMN, resveratrol, metformin — where does he agree/disagree with Sinclair?
  - Exercise as the #1 longevity lever — his specific framework (Zone 2, VO2 max, strength)
  - Sleep, emotional health as longevity pillars
  - His view on rapamycin (he takes it; more cautious framing than Sinclair)
  - Biomarker tracking: ApoB, Lp(a), insulin, glucose — what he monitors and why
  - Business / network: Early Medical, The Drive podcast, relationships with Sinclair, Peter Diamandis, Bryan Johnson
  - Any known controversies (Epstein email disclosure noted in Wikipedia — surface and assess)
- **Seed context from existing knowledge:**
  - Sinclair profile links to Attia as "respectful but more evidence-cautious counterpoint" — Ep. 27 of The Drive with Sinclair is a direct comparison opportunity
  - Metformin research item: Attia has publicly gone back and forth on metformin — he stopped taking it; his reasoning is relevant
  - Resveratrol: Attia is likely aligned with Brenner's critique — surface his specific position
- **Output:** `/twin/outputs/research/people/peter_attia_profile.md` — same structure as Sinclair file
- **Qdrant tags to connect:** `longevity`, `anti-aging`, `metformin`, `medicine-3.0`, `evidence-based`, `knowledge-graph`
- **Status:** Queued

### Docling Embeddings — Explore as Nomic Replacement or Multimodal Augment (2026-06-01) 🟡 DEFERRED — post Phase 2 go/no-go
- **What it is:** Docling is described as a multimodal document processing library/embedding capability (IBM Research, open source). Nich identified it as a potential replacement for nomic-embed-text or augment for non-text ingestion.
- **⚠️ Verify scope before investing:** Docling is primarily known as a document parsing and conversion library (PDF, DOCX, images, tables → structured formats). It may have embedding capabilities, but its primary strength may be the parsing layer *upstream* of embedding rather than the embedding model itself. Related models worth comparing: ColPali, ColQwen (true multimodal retrieval including visual document understanding). **First step when triggered: confirm exactly what Docling does vs. what was intended — don't assume.**
- **Potential roles in the twin:**
  - **Replacement** for nomic-embed-text (current Qdrant embedding model) — evaluate whether it produces better semantic search results on the twin's actual content (identity files, decision logs, research docs)
  - **Augment** for non-text insertions — if the twin ever ingests images, PDFs, diagrams, audio transcripts, or structured tables, Docling may handle these natively where nomic-embed-text would require preprocessing or be a poor fit
- **Considerations given current architecture:**
  - Current setup: Ollama runs nomic-embed-text locally; embeddings generated at upsert time; Qdrant stores vectors + payload. Any replacement slots in at the embedding generation step.
  - **Collection compatibility:** Switching embedding models requires re-embedding the entire collection — vectors from different models are not comparable. Migration path: new collection → re-upsert all documents → validate retrieval quality → cut over. Not trivial.
  - **Dimensionality:** nomic-embed-text outputs 768-dim vectors. A different dimensionality requires a new Qdrant collection (vector size is fixed at creation).
  - **Self-hosted fit:** Docling is open source and designed for local/on-prem use — consistent with the twin's vendor-independence principle and existing Ollama + self-hosted pattern.
  - **Retrieval quality bar:** Any replacement must clear the same adversarial retrieval tests from Spike 1 (stratified snapshot including near-duplicates). Don't swap models on vibes.
- **Trigger for exploration:** Phase 2 go/no-go complete AND a concrete non-text ingestion use case emerges (e.g., PDF research papers, images, structured biomedical data from Elephas work)
- **First step when triggered:** Confirm Docling's actual embedding capabilities vs. parsing capabilities. Then benchmark against nomic-embed-text on the Spike 1 stratified snapshot — same test set, side-by-side retrieval scores.

### Anti-Sycophancy Evaluator (2026-05-30) 🟡 DEFERRED — pending nanobot
- **Problem:** LLMs are engineered for agreeableness. Prolonged sessions can become echo chambers where deference to the user compromises logical integrity and response quality.
- **Proposed solution:** An evaluator-like agent (or equivalent capacity) that reviews responses through the lens of: *"Is this logically sound and independently defensible, or is agreeableness compromising the content?"*
- **Default behavior:** Log evaluation scores + flag when a response is deemed compromised — visibility first
- **Future action modes (beyond logging):**
  - Silent re-draft — evaluator triggers a response revision; user sees only the improved version
  - Escalation alert — user is notified with the original + evaluation note
  - Action mode should be configurable per session or per response type
- **Evaluator modes (configurable):**
  - `off` — disabled for low-stakes/casual sessions where evaluation overhead isn't warranted
  - `log` (default) — post-response observer; score and flag only, no re-draft triggered
  - `escalate` — upstream gatekeeper mode; evaluator intercepts before delivery and can trigger re-draft, inject system prompt modifications, or initiate a second generation pass. For high-stakes work: architecture decisions, investment analysis, EEF scoring
- **Implementation architecture:**
  - **Starting point:** Post-response lifecycle hook — evaluator reviews outgoing response before it reaches the user. Clean, low-latency integration in `log` mode.
  - **Escalation upgrade path:** `escalate` mode moves the evaluator upstream — hook position shifts from observer to pre-delivery gatekeeper, enabling system behavior modification before the response is sent.
  - **Mode progression:** `log` (observe outgoing) → `escalate` (intercept and intervene upstream)
  - Evaluation criteria: logical consistency, unsupported claims, deference signals (position reversals without new evidence), omission of relevant counterarguments
  - Scoring rubric TBD — lightweight structured output from secondary model call
  - Mode selection: `/evaluator off|log|escalate` or inferred from task context
- **Dependency:** Nanobot implementation (lifecycle hooks required for clean integration)
- **Priority:** Backlog — log now, implement post-nanobot

### EEF v0.2 — Finalize & Apply (2026-05-28) 🔶 IN PROGRESS
- **What's done:** Full axis definitions (CV, PR, PI, TF 1-5; FH, SY 1-3), filters/release signals, classification tiers, two scored examples (Digital Twin ✅, Stellar Pro ❌)
- **Next steps:**
  1. Write full EEF v0.2 doc → `/twin/outputs/frameworks/eef_v0.2.md`
  2. Update `knowledge/frameworks.md` with v0.2 summary
  3. Apply scores to all projects → `/twin/outputs/frameworks/eef_analysis_2026-05.md`
- **Scope for scoring:** Consulting, Digital Twin, Investment Analytics, Supply Chain Doc Intelligence, Healthcare/Mental Health, Adaptive Learning, Individuated State Modeling, Fidget Bracelet, Stellar Pro

### Founder Knowledge — Lingo, Concepts & Mental Models (2026-05-27)
- [ ] Produce founder vocabulary reference doc — ICP, MRR/ARR, CAC, LTV, PMF, churn, runway, burn rate, GTM, moat, TAM/SAM/SOM, north star metric
- **Store as:** `/twin/outputs/reference/founder_vocabulary.md`

### GitHub Issues
- ✅ `bug: context threshold alerts regression` → `droid-me` — pushed 2026-05-30
- ✅ `feat: add /context command as handler-level bypass` → `droid-me` — pushed 2026-05-30
- ✅ `feat: add score_threshold parameter to qdrant_search` → `droid-me` — pushed 2026-05-30
- [ ] Test suite issue → `offlabel-dev` (`outputs/github_issues/offlabel-dev_test_suite_issue.md`) — needs reformatting
- [ ] `bug: percent_used calculation` → `droid-me` (`outputs/github_issues/percent_used_bug.md`) — DRAFT ONLY, push conditionally if alerts regression issue doesn't resolve it

### Security Runbooks (2026-05-25)
- [ ] Credential compromise response checklist → `/twin/outputs/runbooks/credential_compromise_response.md`
- [ ] Credential hygiene best practices for agentic systems → `/twin/outputs/runbooks/credential_hygiene_best_practices.md`
- **Known gap:** Personal tokens used where agent-scoped tokens should be

### Memory Cleanup
- [ ] Remove premature Qdrant entry for Alpaca critical review (ID: `4303b5aa-674b-49ac-8054-10dcd496fc73`)

### Spellcheck / Typo Correction Layer (2026-05-28)
- [ ] Build spellcheck layer between Nich's raw input and twin consumption (Telegram pre-processing)
- **Goal:** Silently correct typos; log corrections without being intrusive

### Research — Metformin: Anti-Aging & Inflammation Suppression (added 2026-06-07)
- **Scope:** AMPK activation, mTOR inhibition, mitochondrial effects; anti-inflammatory evidence base; TAME trial; off-label supplement use, dosing, safety, contraindications; longevity community consensus
- **Cross-reference:** Sinclair profile (`outputs/research/people/david_sinclair_profile.md`) — takes 1g/day, skips on exercise days
- **Output:** `/twin/outputs/research/metformin_anti_aging.md`
- **Status:** Queued

### Phase 1b Enhancements *(lower priority — many obsoleted by nanobot)*
- [ ] Google Drive write operations
- [ ] Calendar search/list
- [ ] Multi-account support research
- [ ] Troubleshooting pattern documentation

### Lifestyle / Ongoing Practices
- [ ] **Wine log** → `/twin/outputs/personal/wine_log.md`
- [ ] **Beer log** → `/twin/outputs/personal/beer_log.md`
- [ ] **Personal site & blog updates** — weekly minimum; builder.npdana.pro
- [ ] **Monthly EEF review** — revisit scores, update TF and SY

### Product Concepts
*Full concept files in `/twin/outputs/product_concepts/`*
- Individuated State Modeling, Adaptive Learning Platform, Healthcare/Mental Health Assistant, Supply Chain Document Intelligence, Investment Analytics Framework, Fidget Bracelet

---

## Recently Completed
- ✅ Stage 0.5 — Spike 3 prompt set ratified, context block finalized (2026-06-13)
- ✅ offlabel.dev deployment — live at offlabel.dev (2026-06-07)
- ✅ Memory retrieval validation (2026-05-25) — 17/20 pass, 9 Qdrant gaps filled
- ✅ GitHub Issue #1: `/model` command merged (2026-05-23)
- *Full history: `/twin/memories/archive/completed_tasks_2026_Q1.md`*
