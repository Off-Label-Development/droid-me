# Decisions Log

*Recent decisions (past 2 weeks). Older decisions archived in `/twin/memories/archive/`*

---

## 2026-05-23 — Phase 1b assessment: nanobot pivot can happen as soon as offlabel.dev resolves
- Reviewed remaining Phase 1b backlog (5 items: memory retrieval validation, Drive writes, calendar search, multi-account support, troubleshooting docs)
- **Finding:** None of the 5 backlog items are blockers — all are incremental surface-area expansions, not capability gaps
- **Finding:** The two nanobot spikes (Qdrant MCP bridge + trust controls via lifecycle hooks) are the only real gate to a pivot decision
- **Finding:** `/model` command merge closes the last model routing gap that was blocking nanobot consideration
- **Decision:** June 1 checkpoint date was a placeholder — pull it forward as soon as offlabel.dev is resolved and transparency fixes land clean
- **Sequence:** (1) Transparency/observability fixes done → (2) offlabel.dev resolved → (3) Run nanobot spikes immediately → (4) Go/no-go on pivot
- **Phase 1b backlog items** can proceed in parallel with or after the nanobot decision; they're not architecture-dependent

## 2026-04-08 — Nanobot Phase 1b pivot deferred to June 1 checkpoint
- Completed nanobot reassessment research (37.8K stars, daemon architecture, 10+ channels, MCP support)
- Evaluated against Week 4 Tier 1 items (persistent server, error handling, Docker restart, Tailscale Funnel)
- **Decision:** Stay with Phase 1a architecture for immediate Tier 1 completion (4-6 hours estimated)
- **Rationale:** Nanobot daemon/multi-channel wins offset by memory regression (file-based only, no vector DB), model routing gap (no Haiku/Sonnet/Opus dispatch), and trust taxonomy gap (no approval gates)
- **Action:** Execute two integration spikes at June 1: (1) Qdrant MCP bridge, (2) Trust controls via lifecycle hooks
- **If spikes pass:** Adopt nanobot as Phase 1b runtime layer, keep existing Qdrant memory + model routing + trust taxonomy
- **If spikes fail:** Build custom daemon layer using nanobot patterns as reference, or migrate to LangGraph
- Research stored in `/twin/outputs/research/2026-04-04_nanobot_evolution/`

## 2026-04-08 — Week 4 Tier 1 focus confirmed, launchd plist complete
- Persistent webhook server via launchd plist now functional
- Remaining Tier 1: Tailscale Funnel reboot persistence, Docker restart policies, error handling + Telegram notifications
- Travel departure deadline: Apr 13
- Decision: Prioritize travel-readiness over platform exploration

## 2026-03-30 — Active memory pruning executed
- Archived Q1 decisions (Feb 25 - Mar 21) to `/twin/memories/archive/decisions_2026_Q1.md`
- Condensed publication tree details in current_projects.md
- Removed completed Week 2-3 tasks from task_queue.md
- Rationale: Active memory footprint growing (~22KB), impacting context efficiency
- Result: ~6KB reduction (~27% savings), cleaner working memory

## 2026-03-30 — Publication Tree Research marked COMPLETE
- Phase 4 (CV cross-reference) identified 7 additional conference abstracts/proceedings from PhD period
- Total bibliography: 32+ publications (2010-2026)
- PhD period: COMPREHENSIVE (14 publications, validated via CV)
- Industry period: COMPREHENSIVE (5 publications)
- Elephas period: COMPREHENSIVE at title/abstract level (13+ publications)
- Refinement opportunity: 8-10 Elephas posters have partial author lists, can extract later if needed
- Decision: Mark research COMPLETE, defer full author list extraction to "when needed"
- Files stored in `/twin/outputs/research/publication_tree/RESEARCH_COMPLETE.md`

## 2026-03-28 — Week 3 Telegram integration complete
- Telegram bot successfully created and connected
- Message handling operational via Telegram interface
- Remote access validated from phone
- Week 3 milestone achieved
- Moving to Week 4 polish phase
