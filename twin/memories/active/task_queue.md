# Task Queue

## Active Development (May 2026)

### 🚨 Composio Security Incident — MONITOR & RESPOND (2026-05-24)
- [ ] **Check email** — Composio will contact impacted users directly; if no email, likely not affected
- [ ] **GitHub token audit** — Composio revoked all GitHub tokens as precaution; re-auth GitHub connection in Composio dashboard when service restores
- [ ] **Review GitHub activity** — Check Off-Label-Development org and personal account for any unexpected activity in the last 8+ hrs
- [ ] **Re-authenticate Composio** — Re-auth all connected accounts (GitHub, Gmail, etc.) once Composio service is restored
- [ ] **Monitor status page** — https://status.composio.dev/ — three active incidents: MCP connections, CLI, auth dashboard
- **Incident details:** Unauthorized access to internal systems; attacker obtained elevated access via agentic tool chain and executed arbitrary code in their sandbox. GitHub tokens for a small % of users were compromised. Composio has revoked all GitHub tokens proactively.
- **Attack vector confirmed:** Composio internal systems only — SDKs, CLI binary, and supply chain verified safe
- **Recommendation per Composio:** Re-auth accounts + review GitHub usage over last 8 hrs
- **Current service impact:** MCP connections broken → explains all `Error while communicating with MCP server` errors in logs since May 23 (NOT a code bug)

### 🔧 Composio Tool Instantiation — BLOCKED (pending Composio recovery)
- [ ] Verify MCP connection re-establishes cleanly once Composio resolves their outage
- [ ] If MCP doesn't auto-recover after their fix → then investigate dispatcher.py implementation
- **Symptom:** Zero Composio tools visible — only Qdrant, Tavily, filesystem tools present
- **Root cause:** Composio platform outage (confirmed via status page), NOT a local code issue
- **Dependency:** Composio service restoration

### 🔧 Transparency & Observability Fixes — IN PROGRESS
- [ ] Tool call usage reporting — debugging in progress (May 23)
- [ ] Context usage reporting — debugging in progress (May 23)
- **Purpose:** Provide visibility into session state
- **Blocking:** offlabel.dev deployment validation

### 🔧 offlabel.dev — Testing & Deployment — BLOCKED (pending Composio recovery)
- [ ] Resolve deployment issues
- [ ] Validate live site
- **Dependency:** Composio recovery → tool instantiation verified → then re-evaluate write reliability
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
