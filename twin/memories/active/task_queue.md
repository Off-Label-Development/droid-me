# Task Queue

## Priority: Now (Week 4 - Post Tier 1)

### Tier 1 — Must Have Before Travel (Apr 17)
- [x] Persistent webhook server (launchd plist) — ✅ COMPLETE (Apr 8)
- [x] Persistent Tailscale Funnel (verify `--bg` survives reboot) — ✅ COMPLETE (Apr 8)
- [x] Qdrant + Ollama Docker containers: `restart: unless-stopped` confirmed — ✅ COMPLETE (Apr 8)
- [x] Error handling: agent errors don't crash the server, reported to Telegram — ✅ COMPLETE (Apr 8)

**Status:** All Tier 1 items complete. Travel-ready baseline achieved.

### Capability Validation (Before Apr 17 departure)
- [x] Write runbooks for common tasks — ✅ COMPLETE (Apr 9) — 7 operational guides
- [x] Test multi-step workflows end-to-end — ✅ COMPLETE (Apr 17) — 5 comprehensive tests
  - [x] Research + summarize + document (Pattern 1) — ✅ PASSED (Mykonos excursions, 8-turn workflow)
  - [x] GitHub search + write operations (Pattern 3) — ✅ PASSED (Read-only + issue creation with approval)
  - [x] Calendar operations (Pattern 2 partial) — ✅ PASSED (Create events + invites + RSVP tracking)
  - [x] Gmail operations (Pattern 2 full) — ✅ PASSED (Search + draft + send with approval)
  - [x] Google Drive read operations — ✅ PASSED (Search, metadata, ownership verification)
- [x] Edge case testing — ✅ 15+ EDGE CASES VALIDATED (Apr 17)
  - [x] Content extraction failures — ✅ Handled gracefully
  - [x] Large response handling — ✅ 175K token response auto-saved to workbench
  - [x] Organization repo access — ✅ Off-Label-Development/* verified
  - [x] Approval checkpoints — ✅ Trust taxonomy working
  - [x] Multi-step dependency handling — ✅ 8-turn workflow successful
  - [x] Search refinement — ✅ Autonomous optimization working
  - [x] Pagination handling — ✅ Data completeness verified
  - [x] Context synthesis from memory — ✅ Friction log → GitHub issue
  - [x] Duration calculations — ✅ 8h 15min flight time calculated correctly
  - [x] Timezone handling — ✅ Central Time correctly applied
  - [x] RSVP tracking — ✅ Bidirectional sync validated
  - [x] Self-invite edge case — ✅ Handled gracefully
  - [x] Timestamp inconsistency detection — ✅ Ownership verification (Drive shared file vs. owned file reporting)
  - [x] Multi-recipient email drafts — ✅ Two recipients handled correctly
  - [x] Relative time calculation — ✅ "Tonight at 8 PM" → correct datetime
- [x] Document test results — ✅ COMPLETE (Apr 17) — 6 comprehensive test reports (67KB documentation)

**Status:** ✅ **TRAVEL-READY — EXCELLENT CONFIDENCE**

### Memory Cleanup
- [ ] Remove premature Qdrant entry for Alpaca critical review (ID: `4303b5aa-674b-49ac-8054-10dcd496fc73`) — need delete function or manual DB access

### Telegram Message Handling Enhancement
- [ ] Implement message continuation detection (see `/twin/outputs/technical_specs/telegram_message_continuation_handling.md`)
  - [ ] Add `is_potentially_truncated()` check for messages at/near 4096 character limit
  - [ ] Implement `MessageBuffer` class with timeout logic
  - [ ] Add continuation prompt ("Waiting for additional content...")
  - [ ] Support explicit completion signals (`DONE`, `[COMPLETE]`)
  - [ ] Test with 4096-char, 4090-char, and 8000+ char messages

## Active Development

### GitHub Issue #1: Model Switching Command
- **Repository:** Off-Label-Development/droid-me
- **Issue:** Add runtime model switching via `/model` command
- **Status:** Open (created 2026-04-17)
- **Assignee:** NichD
- **URL:** https://github.com/Off-Label-Development/droid-me/issues/1
- **Scope:** Tactical fix for Phase 1a/1b boundary
- **Estimated effort:** ~1.5 hours
- **Acceptance criteria:** 7 checkboxes (command wiring, model mapping, context reset, error handling, documentation)

## Backlog / Ideas

### Phase 1b Enhancements (Post-Travel)
- [ ] **Memory retrieval validation** — Test Qdrant semantic search ("What do you remember about X?")
- [ ] **Google Drive write operations** — Test upload, folder creation, permission management
- [ ] **Calendar search/list** — Test "What's on my calendar tomorrow?" workflow
- [ ] **Multi-account support research** — Investigate Composio multi-connection architecture
- [ ] **Troubleshooting pattern documentation** — Build as real failures occur during travel

### Product Concepts
- [ ] **Fidget bracelet / prayer wheel hybrid** (2026-04-09) — bracer/bracelet with fidget instances that double as prayer wheel mechanism
  - Potential domains: mindfulness tools, wearable design, multi-sensory engagement
  - No active development — capture for future exploration

## Recently Completed
- ✅ **Gmail multi-step workflow validated** (2026-04-17): Search + calendar + draft + send with approval — PASSED, production-ready
- ✅ **Google Drive read operations validated** (2026-04-17): Search, metadata retrieval, ownership verification, shared vs. owned file distinction
- ✅ **Testing suite complete** (2026-04-17): 5 comprehensive tests, 6 test reports (67KB documentation), travel readiness validated
- ✅ Runbook 6 Calendar test: Create events + invites + RSVP tracking (2026-04-17) — PASSED, production-ready
- ✅ Runbook 4 Pattern 3 (full workflow): GitHub issue creation with approval checkpoint (2026-04-17) — PASSED, production-ready
- ✅ Runbook 4 Pattern 3 (read-only): List repos + search issues (2026-04-17) — PASSED, travel-ready
- ✅ Runbook 4 Pattern 1: Research → Summarize → Document workflow (2026-04-17) — PASSED, travel-ready
- ✅ Mykonos excursions research: 8 advanced searches, comparison table, booking links (2026-04-17)
- ✅ Runbooks first pass: 7 operational guides generated (2026-04-09)
- ✅ Tier 1 complete: Persistent server, Tailscale Funnel, Docker restart policies, error handling (2026-04-08)

*Older completions archived to `/twin/memories/archive/completed_tasks_2026_Q1.md`*
