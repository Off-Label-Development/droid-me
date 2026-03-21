# Interaction Patterns

*What works and what doesn't in collaboration. Updated as patterns emerge.*

## Works Well
- Leading with answers, then explaining
- Code examples over abstract descriptions
- Explicit tradeoff naming
- Pushing back on suboptimal directions
- **Dating all memory entries (YYYY-MM-DD format)**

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
