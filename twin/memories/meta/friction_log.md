# Friction Log

*This becomes the requirements document for Phase 1b (June 1 checkpoint).*

## Template

### Entry [DATE]
- **Situation:** What were you trying to do?
- **Friction:** What couldn't the twin do?
- **Root Cause:** Invocation-only? Missing tool? Memory gap? Model limitation?
- **Would 1b solve this?** Yes/No/Partially — how?
- **Severity:** Minor annoyance / Workflow blocker / Capability gap

---

### Entry 2026-03-28 — Message Loop Detection Failure
- **Situation:** User sent identical message 8 times consecutively during Alpaca research session
- **Friction:** Twin has no mechanism to detect message loops, break conversation state, or alert external systems. Can only refuse and explain repeatedly, burning tokens without resolution
- **Root Cause:** No conversation state analysis, no loop detection algorithm, no external notification capability when anomalous patterns detected
- **Would 1b solve this?** Yes — implement conversation pattern analysis to detect repetition (>3 identical messages = trigger), automatic Telegram notification to Nich: "Session stuck in loop, manual intervention needed", option to auto-terminate conversation after threshold
- **Severity:** Workflow blocker (wastes tokens, prevents productive interaction, no escape mechanism)

---

### Entry 2026-03-28 — No --replace Flag for Qdrant Reindexing
- **Situation:** Specific source document (e.g., build_bible.md) has evolved and needs reindexing in Qdrant. Want to delete old chunks and reindex in one atomic operation
- **Friction:** Current chunk_and_upsert.py requires manual two-step process: (1) identify and delete old chunks via Qdrant UI or separate script, (2) run chunk_and_upsert.py. Error-prone, especially for partial updates where some chunks remain valid
- **Root Cause:** chunk_and_upsert.py lacks a `--replace` flag to handle delete-and-reindex atomically for a specific source file
- **Would 1b solve this?** Yes — add `--replace` flag to chunk_and_upsert.py: `python chunk_and_upsert.py --file build_bible.md --replace` deletes all points with `metadata.source = "build_bible.md"` then reindexes. Ensures clean slate, no stale chunks
- **Severity:** Minor annoyance (manual workaround exists but tedious and error-prone)

### Entry 2026-03-28 — No Automated Qdrant Sync for Dynamic Source Documents
- **Situation:** Build documents (e.g., build_bible.md, session notes) evolve during development. Qdrant long-term memory needs to stay in sync as source documents change
- **Friction:** Manual re-embedding and upserting required whenever source documents update. No automated pipeline to detect changes and refresh Qdrant indices
- **Root Cause:** Phase 1a has no document watching or sync automation — Qdrant seeding was one-time manual process. No file change detection, no incremental updates
- **Would 1b solve this?** Yes — automated sync pipeline: file watcher detects changes in `/docs/` → triggers re-embedding → upserts to Qdrant with versioning. Alternative: scheduled batch sync (nightly/weekly) with change detection via file hashes
- **Severity:** Minor annoyance (impacts knowledge freshness, but manual sync is still possible)

### Entry 2026-03-23 — No Token Usage Visibility in CLI
- **Situation:** Running multi-turn conversations, monitoring context window usage and API costs during development and testing
- **Friction:** No visibility into cumulative input token count across conversation turns. Can't tell when approaching context limits or estimate session costs without manual calculation
- **Root Cause:** Phase 1a CLI provides no usage tracking or display — response metadata (usage stats) available from API but not surfaced in UI
- **Would 1b solve this?** Yes — add running token counter to CLI output showing cumulative input tokens across turns, with warning thresholds at 25%/50%/75% of context window (per interaction_patterns.md)
- **Severity:** Minor annoyance (impacts cost monitoring and context management)

### Entry 2026-03-23 — Composio MCP Architecture
- **Situation:** Attempting to gate Composio tool execution via allowlist and intercept MCP tool calls in process_response()
- **Friction:** Composio Rube MCP uses a search-then-execute pattern (COMPOSIO_SEARCH_TOOLS → COMPOSIO_MULTI_EXECUTE_TOOL). Removing discovery tools breaks execution entirely. MCP tool calls execute server-side inside Anthropic's infrastructure — invisible to process_response(), making trust-taxonomy interception impossible at the tool level
- **Secondary issue:** COMPOSIO_SEARCH_TOOLS returns large payloads (~80K input tokens/turn on discovery calls). Cost impact ~$0.24/turn — within Phase 1a budget but warrants monitoring
- **Root Cause:** Rube MCP is a meta-server designed around dynamic discovery, not explicit tool exposure. Wrong fit for fine-grained trust control
- **Would 1b solve this?** Partially — switching to single-toolkit MCPs (GitHub MCP, Gmail MCP) would expose individual tools for allowlist control, but eliminates cross-app automation capability. Alternative: conversation-level approval gates ("May I execute these 3 Gmail tools?") instead of per-tool interception
- **Severity:** Capability gap (blocks implementing trust taxonomy as designed)

### Entry 2026-03-21 — MCP Output Token Limit
- **Situation:** Asking the twin to perform multi-step tasks (e.g., multiple file operations, batch processing)
- **Friction:** MCP tool responses silently truncate at 4096 output tokens, causing apparent task completion with no actual work done
- **Root Cause:** MCP protocol limitation - output token cap with no error surfaced to user
- **Would 1b solve this?** Partially — explicit step-by-step reporting pattern in system prompt, chunked operations for batch work
- **Severity:** Workflow blocker (creates false confidence in task completion)

### Entry 2026-03-21 — No Error Visibility in CLI
- **Situation:** Testing MCP tools, debugging twin behavior, verifying task execution
- **Friction:** No structured logging or error reporting — unclear when calls succeed vs. fail silently, debugging requires manual code inspection
- **Root Cause:** Phase 1a minimal build - basic conversation loop only, no logging infrastructure
- **Would 1b solve this?** Yes — structured logging to file + Telegram error notifications for failures
- **Severity:** Workflow blocker (debugging is blind without visibility into tool execution)

### Entry 2026-03-21 — Limited Traceability for Decision Chains
- **Situation:** Reviewing twin's reasoning for past decisions, understanding why specific actions were taken, debugging unexpected behavior
- **Friction:** No trace of reasoning chains, tool call sequences, or decision rationale — can't reconstruct "why did it do that?"
- **Root Cause:** Phase 1a stores only conversation turns, no structured decision logging or execution traces
- **Would 1b solve this?** Yes — decision trace logging (reasoning → tool calls → outcomes), queryable decision history, execution replay capability
- **Severity:** Capability gap (blocks trust-building and model improvement)
- **Opportunity:** LangSmith has been shown to be a useful resource for agentic system tracing
