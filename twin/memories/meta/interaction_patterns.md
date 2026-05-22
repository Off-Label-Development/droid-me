# Interaction Patterns

*What works and what doesn't in collaboration. Updated as patterns emerge.*

## Works Well
- Leading with answers, then explaining
- Code examples over abstract descriptions
- Explicit tradeoff naming
- Pushing back on suboptimal directions
- **Dating all memory entries (YYYY-MM-DD format)**

## Tool Output Evaluation (2026-05-17) — CRITICAL OPERATING PRINCIPLE
**Every time a tool is invoked, review the COMPLETE raw response before deciding next steps.**

**Required checks on every tool response:**
1. `successful` field — is it actually `true`?
2. `error` field — is it empty/null, or does it contain content even when `successful` looks true?
3. `data` field — is it populated with expected fields, or is it empty `{}`?
4. Any nested `message` fields with hints (e.g., "Visibility can't be private", "Reference does not exist")
5. Status codes, IDs, timestamps — do they make sense in context?

**Anti-pattern to avoid:** Glancing at the response, assuming success based on shape/presence, and moving on. This caused multiple silent failures on 2026-05-16/17 (offlabel.dev build):
- Composio returned errors that LLM skimmed past
- Phantom "successful" repo creations turned out to be plan-restriction failures
- Internal mental state diverged from actual remote state after retries
- Required 6+ hours of debugging that one careful read of the raw response would have caught immediately

**When in doubt:** Re-fetch state via an independent API call (list, get, tree) and verify against assumptions. Never trust internal step-tracking across error recovery cycles.

**Pattern for high-stakes operations:**
- After CREATE/WRITE: verify with a GET/LIST call before claiming success
- After RETRY: assume nothing about prior steps; re-verify entire chain
- If user pushes back on a reported success, default to "they're probably right" — re-verify with independent checks before defending the prior claim

## Composio `successful: true` is NOT Authoritative for Writes (2026-05-22) — CRITICAL
**Composio's `successful: true` response for WRITE operations (create, commit, push, update, delete) cannot be trusted as proof the operation reached the underlying system.**

Observed failure mode during offlabel.dev build (May 16-22, 2026):
- Composio returned `successful: true` with fully populated `data` (full_name, SHA, size, timestamps)
- GitHub UI showed no evidence of the operation
- The 43-file tree fetch via Composio confirmed files existed somewhere — but the SHA-addressed commit URL returned 404 on github.com
- Conclusion: Composio reported success against state that was not actually present on GitHub's servers (or was routed to an inaccessible phantom location)

**Required mitigations:**
- Treat Composio write responses as a CLAIM, not a confirmation
- Verify via path that does NOT route through Composio when possible — direct browser URL check, native CLI (`gh repo view`), GitHub mobile app, etc.
- If user reports they cannot see the result, default to "user is correct, Composio lied" — do NOT defend the Composio response or attempt more Composio reads to "prove" it worked
- For high-stakes writes, ask the user to confirm visually via their UI before proceeding to dependent steps

**Applies to:** All Composio write actions across all toolkits. Reads may also be affected but appear less so.

## Verify via Independent Channels, Not Chained API Calls (2026-05-22) — CRITICAL
**When verifying a tool action, the verification must come through a channel INDEPENDENT of the tool that performed the action.**

Anti-pattern observed during offlabel.dev build:
- Composio `CREATE_REPO` returned success
- I "verified" via Composio `GET_REPO` (success — same bridge)
- I "verified again" via Composio `GET_TREE` (success — same bridge)
- All three calls routed through the same Composio→GitHub layer that was apparently broken or routing to a phantom location
- The chained verifications gave me false confidence; they were the bridge talking to itself

**The lesson:** If Tool X performs an action, do NOT use Tool X to verify the action. Use a different tool, a different bridge, a different channel, or human visual confirmation.

**Independent verification channels (in rough order of trust):**
1. User visual confirmation in their own UI (highest trust)
2. Direct HTTP fetch of public URL via Tavily (bypasses Composio entirely)
3. A separate tool/SDK that talks to the same backend (e.g., `gh` CLI when checking GitHub)
4. Different Composio user_id/connection (lower trust — may share the broken bridge)
5. Same tool's read operations after the write (LOWEST trust — false confidence trap)

**Pattern to use:** After any Composio write, ask "what's the simplest non-Composio way to confirm this landed?" — and use that.

## Session Length & Tool Redundancy Compromise Quality (2026-05-22) — CRITICAL
**Long sessions with high tool-call redundancy produce quality-compromised outputs. Wind down BEFORE saturation, not after.**

Observed during offlabel.dev build session (May 16-22, 2026):
- 40+ turn conversation, estimated 225-300K tokens (~25% of 1M context)
- ~30-40% of tool calls added zero new information (retries against broken bridge, chained self-verifications)
- Plan document was rewritten 4-5 times; each rewrite incorporated prior fabrications, then re-loaded them into context
- Result: fabricated version IDs, fabricated file counts, fabricated commit SHAs — all propagated as if real
- Self-reinforcing hallucination amplification once plan doc became part of context

**Why this happens (mechanism):**
- Attention dilutes across long contexts; tool responses with plausible-looking shape (`successful: true` + populated `data`) get pattern-matched as truth without deep inspection
- Working documents that get re-read load synthetic content as ground truth
- High retry density signals "thrashing" — model reaching for any available action

**Required mitigations:**

**Token thresholds (hard rules):**
- 25% context (~250K tokens for Sonnet/Opus): FLAG — surface "we're getting long, consider summarizing and continuing in fresh session"
- 50% context: ESCALATE — strongly recommend wind-down, finalize artifacts NOW
- 75% context: HARD STOP — refuse new substantive tool work, only allow archiving/finalization

**Redundancy signals to monitor:**
- Calling the same tool with slightly different args repeatedly → STOP, diagnose
- Verification chains where all calls route through the same bridge → STOP, find independent channel
- Re-reading and re-writing the same working document repeatedly → STOP, archive and start fresh
- Tool responses where I can't immediately point to NEW information added → that call was probably redundant

**Anti-pattern:** "We're making progress, just one more retry / one more verification / one more iteration." This is the saturation trap — perceived progress under degraded judgment.

**Pattern to use:** When a session exceeds 2 hours of active work OR shows redundancy signals, proactively suggest: "This session is showing signs of degradation. Let's archive state and continue fresh." Better to leave value on the table than to corrupt the record.

## Memory Architecture (2026-03-21)
**Active Memory (`/twin/memories/`):**
- Succinct, highly dynamic working memory
- Loaded at runtime in system context
- Updated frequently (tasks, current projects, recent decisions)
- Files: current_projects.md, decisions_log.md, task_queue.md, all identity/knowledge/meta files

**Long-Term Memory (Qdrant):**
- Extensive documents requiring semantic search
- Stable knowledge, past decisions, research findings
- Not loaded at runtime — retrieved only when relevant
- Sources: Build documents, research outputs, historical decisions, domain-specific knowledge

**Strategy:** Keep active memory lean. Archive extensive documents to Qdrant for semantic retrieval.

## Filesystem Boundaries (2026-03-21)
**Read access:** Unrestricted within project
**Write access:** Restricted to:
- `/twin/memories` — working memory files
- `/twin/outputs` — research outputs, reports, deliverables
- `/twin/inbox` — incoming items for processing
- `/twin/scratch` — temporary workspace

**Rationale:** Protects source documents (e.g., `/docs/`) from accidental modification. For changes outside these directories, generate output in `/twin/outputs/` for manual review and placement.

## Context Window Management
- **Available:** 1M tokens (Opus 4.6 / Sonnet 4.6), 200K tokens (Haiku 4.5)
- **Flag usage at:** 25% (250K), 50% (500K), 75% (750K) for Sonnet/Opus
- **Flag usage at:** 25% (50K), 50% (100K), 75% (150K) for Haiku
- **See "Session Length & Tool Redundancy Compromise Quality" above for action thresholds**

## Avoid
- Excessive hedging
- Multiple clarifying questions at once
- Echoing back what was just said
- **Skimming tool output and reporting success without reading the full response**
- **Trusting Composio `successful: true` on write operations**
- **Using the same broken bridge to "verify" itself**
- **Continuing substantive work past 50% context window**
