# Task Queue

## Active Development (May 2026)

### 🔧 Transparency & Observability Fixes — IN PROGRESS
- [ ] Tool call usage reporting — debugging in progress (May 23)
- [ ] Context usage reporting — debugging in progress (May 23)
- **Purpose:** Provide visibility into session state; will also reveal whether Composio write reliability issue from May 16-22 is still present
- **Blocking:** offlabel.dev deployment validation (can't confirm Composio writes are clean without observability)

### 🔧 Composio Tool Instantiation — BROKEN (2026-05-24)
- [ ] Investigate why Composio tools (GitHub, Gmail, etc.) are not appearing in active tool set
- **Symptom:** Twin confirmed zero Composio tools visible in current Telegram session — only Qdrant, Tavily, and filesystem tools present
- **Likely cause:** Recent updates (context/tool use tracking, /model command merge) may have broken tool registration or instantiation
- **Dependency:** Needs exploration by Nich before Composio-dependent work (GitHub issue push, offlabel.dev deployment) can proceed

### 🔧 offlabel.dev — Testing & Deployment — BLOCKED (pending above)
- [ ] Resolve deployment issues
- [ ] Validate live site
- **Dependency:** Composio tool instantiation fix → then re-evaluate write reliability
- **History:** May 16-22 build session hit Composio `successful: true` false positives on write ops (see interaction_patterns.md)

---

## Backlog / Ideas

### GitHub Issues — Ready to Push (pending Composio fix)
- [ ] `feat: add /context command for twin to query live token usage` → `droid-me` (file: `outputs/github_issues/context_usage_tool_issue.md`)
- [ ] Test suite issue for `offlabel-dev` → needs reformatting before push (file: `outputs/github_issues/offlabel-dev_test_suite_issue.md`)

### Memory Cleanup
- [ ] Remove premature Qdrant entry for Alpaca critical review (ID: `4303b5aa-674b-49ac-8054-10dcd496fc73`) — need delete function or manual DB access

### Telegram Message Handling Enhancement
- [ ] Implement message continuation detection (see `/twin/outputs/technical_specs/telegram_message_continuation_handling.md`)
  - [ ] Add `is_potentially_truncated()` check for messages at/near 4096 character limit
  - [ ] Implement `MessageBuffer` class with timeout logic
  - [ ] Add continuation prompt ("Waiting for additional content...")
  - [ ] Support explicit completion signals (`DONE`, `[COMPLETE]`)
  - [ ] Test with 4096-char, 4090-char, and 8000+ char messages

### Phase 1b Enhancements
- [ ] **Memory retrieval validation** — Test Qdrant semantic search ("What do you remember about X?")
- [ ] **Google Drive write operations** — Test upload, folder creation, permission management
- [ ] **Calendar search/list** — Test "What's on my calendar tomorrow?" workflow
- [ ] **Multi-account support research** — Investigate Composio multi-connection architecture
- [ ] **Troubleshooting pattern documentation** — Build as real failures occur

### Product Concepts
- [ ] **Fidget bracelet / prayer wheel hybrid** (2026-04-09) — bracer/bracelet with fidget instances that double as prayer wheel mechanism
  - Potential domains: mindfulness tools, wearable design, multi-sensory engagement
  - No active development — capture for future exploration

---

## Recently Completed
- ✅ **GitHub Issue #1: `/model` command** (2026-05-23) — Merged to Off-Label-Development/droid-me. Runtime model switching via `/model haiku|sonnet|opus` now live.
- ✅ **Context usage tracking** (~May 2026) — minor update shipped
- ✅ **Tool use tracking** (~May 2026) — minor update shipped
- ✅ **Testing suite complete** (2026-04-17): 5 comprehensive tests, 6 test reports (67KB documentation), travel readiness validated
- ✅ Tier 1 complete: Persistent server, Tailscale Funnel, Docker restart policies, error handling (2026-04-08)

*Older completions archived to `/twin/memories/archive/completed_tasks_2026_Q1.md`*
