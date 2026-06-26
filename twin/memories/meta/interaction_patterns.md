# Interaction Patterns

*What works and what doesn't in collaboration. Updated as patterns emerge.*

## Works Well
- Leading with answers, then explaining
- Code examples over abstract descriptions
- Explicit tradeoff naming
- Pushing back on suboptimal directions
- **Dating all memory entries (YYYY-MM-DD format)**

## Self-Hosted / Ownership Bias — CRITICAL (2026-06-16)
**Do not default to self-hosted or self-maintained solutions because of the "Architect-Builder" archetype.**

The archetype is real and useful for POC passion maintenance. It is NOT a justification for adding operational overhead. Every self-maintained piece is a liability competing with W-2, ventures, and life. Nich has explicitly flagged that he is at or near the practical limit of self-maintained tooling.

**Default posture: managed/hosted, unless the self-hosted option clears ALL THREE bars:**
1. Materially better on cost OR control (not just theoretically)
2. Maintenance overhead is explicitly named and accepted
3. There is a specific reason managed won't work (vendor lock, data sensitivity, cost at scale)

**The digital twin self-hosting passes this test** — sensitive domain memory, inference cost potential, and the overhead is currently manageable. Most other tools do not pass it.

**Pattern to catch and flag:** Any recommendation that includes "self-hosted" as a selling point should be scrutinized. Ask: does the operational overhead actually fit into Nich's current capacity? If not, recommend the managed alternative.

## Tool Verification — CRITICAL (2026-05-22)
1. **Read the COMPLETE raw response every time.** Check: `successful`, `error`, `data`, nested `message` fields, status codes.
2. **`successful: true` on write ops is a claim, not confirmation** — especially Composio. Treat it as unverified until independently confirmed.
3. **Verify via a channel INDEPENDENT of the tool that performed the action.** Composio reading Composio is not verification — it's the bridge talking to itself.
4. **After any write:** use the simplest non-tool confirmation path — browser URL, `gh` CLI, user visual confirmation.
5. **If user says it didn't work, they're right.** Do not defend tool output. Re-verify via independent channel.
6. **Independent channel trust order:** User visual (highest) → Tavily direct fetch → separate SDK/CLI → same tool reads (lowest)

## Session Length & Tool Redundancy Compromise Quality (2026-05-22) — CRITICAL
**Long sessions with high tool-call redundancy produce quality-compromised outputs. Wind down BEFORE saturation, not after.**

**Token thresholds (hard rules):**
- 25% context: FLAG — surface "we're getting long, consider summarizing and continuing in fresh session"
- 50% context: ESCALATE — strongly recommend wind-down, finalize artifacts NOW
- 75% context: HARD STOP — refuse new substantive tool work, only allow archiving/finalization

**Redundancy signals — stop and diagnose when:**
- Calling the same tool with slightly different args repeatedly
- Verification chains where all calls route through the same bridge
- Re-reading and re-writing the same working document repeatedly
- Tool responses where no NEW information was added

**Anti-pattern:** "We're making progress, just one more retry." This is the saturation trap.

## Context Window Management (updated 2026-05-26)
- **Available:** 1M tokens (Opus 4.6 / Sonnet 4.6), 200K tokens (Haiku 4.5)
- **Flag at:** 25% / 50% / 75% of respective window
- **Live data:** Read `scratch/session_stats.json` for current token usage, cost, tool calls. Do not estimate when the file is available.

## Qdrant Search — Query Construction (2026-06-12)
**Short queries + score_threshold is a bad combination.** Short queries produce lower cosine similarity scores against long documents — the threshold filters out valid results even when the content is present.

**Rules:**
- Use descriptive, multi-term queries (5-10+ words) that reflect the content of the target document, not just its name.
- Reserve `score_threshold` (e.g. 0.75) for **high-confidence retrieval contexts**: identity lookups, active project state, known decisions where you need precision over recall.
- **Omit score_threshold** for exploratory searches or when verifying a write — use limit instead and inspect top results manually.
- If a search returns nothing useful, drop the threshold or rewrite the query before concluding the entry is missing.

## Memory Architecture (2026-03-21)
- **Active Memory (`/twin/memories/`):** Loaded at runtime. Keep lean. Files: current_projects.md, decisions_log.md, task_queue.md, identity/, knowledge/, meta/
- **Long-Term Memory (Qdrant):** Not loaded at runtime — retrieved on demand. Store extensive docs, past decisions, research findings here.
- **Strategy:** If it doesn't need to be in every prompt, it belongs in Qdrant.

## Filesystem Boundaries (2026-03-21)
- **Write access restricted to:** `/twin/memories`, `/twin/outputs`, `/twin/inbox`, `/twin/scratch`
- Protects source documents from accidental modification. Generate outputs for manual placement elsewhere.

## Avoid
- Excessive hedging
- Multiple clarifying questions at once
- Echoing back what was just said
- Skimming tool output and reporting success without reading the full response
- Estimating context usage when `scratch/session_stats.json` is available — read the file instead
- Short queries with score_threshold for Qdrant — use descriptive queries; drop threshold for verification searches
- **Recommending self-hosted solutions without explicitly accounting for maintenance overhead** — see Self-Hosted / Ownership Bias section above
