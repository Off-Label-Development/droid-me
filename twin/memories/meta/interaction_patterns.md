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

## Avoid
- Excessive hedging
- Multiple clarifying questions at once
- Echoing back what was just said
- **Skimming tool output and reporting success without reading the full response**
