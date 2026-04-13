# Task Queue

## Priority: Now (Week 4 - Post Tier 1)

### Tier 1 — Must Have Before Travel (Apr 13)
- [x] Persistent webhook server (launchd plist) — ✅ COMPLETE (Apr 8)
- [x] Persistent Tailscale Funnel (verify `--bg` survives reboot) — ✅ COMPLETE (Apr 8)
- [x] Qdrant + Ollama Docker containers: `restart: unless-stopped` confirmed — ✅ COMPLETE (Apr 8)
- [x] Error handling: agent errors don't crash the server, reported to Telegram — ✅ COMPLETE (Apr 8)

**Status:** All Tier 1 items complete. Travel-ready baseline achieved.

### Memory Cleanup
- [ ] Remove premature Qdrant entry for Alpaca critical review (ID: `4303b5aa-674b-49ac-8054-10dcd496fc73`) — need delete function or manual DB access

### Telegram Message Handling Enhancement
- [ ] Implement message continuation detection (see `/twin/outputs/technical_specs/telegram_message_continuation_handling.md`)
  - [ ] Add `is_potentially_truncated()` check for messages at/near 4096 character limit
  - [ ] Implement `MessageBuffer` class with timeout logic
  - [ ] Add continuation prompt ("Waiting for additional content...")
  - [ ] Support explicit completion signals (`DONE`, `[COMPLETE]`)
  - [ ] Test with 4096-char, 4090-char, and 8000+ char messages

### Capability Validation (Before Apr 13 departure)
- [x] Write runbooks for common tasks — ✅ COMPLETE (Apr 9) — first pass in `/twin/outputs/runbooks/`
- [ ] Define 3-5 real-world test scenarios for Telegram interface
- [ ] Test multi-step workflows end-to-end:
  - [ ] Research + summarize workflow
  - [ ] Calendar check + email draft workflow
  - [ ] GitHub search + update workflow
- [ ] Edge case testing:
  - [ ] API failures and rate limits
  - [ ] Large context scenarios (summarize vs. full detail)
  - [ ] Multi-step dependency handling
- [ ] Performance baseline measurement (response times, token usage, cost)
- [ ] Document troubleshooting patterns
- [ ] Create quick reference for Telegram commands

### Friction Log
- [ ] Track challenges in multi-step workflows via Telegram
- [ ] Document error recovery patterns
- [ ] Note context preservation issues across turns

## Backlog / Ideas

### Product Concepts
- [ ] **Fidget bracelet / prayer wheel hybrid** (2026-04-09) — bracer/bracelet with fidget instances that double as prayer wheel mechanism
  - Potential domains: mindfulness tools, wearable design, multi-sensory engagement
  - No active development — capture for future exploration

## Recently Completed
- ✅ Runbooks first pass: 7 operational guides generated (2026-04-09)
- ✅ Tier 1 complete: Persistent server, Tailscale Funnel, Docker restart policies, error handling (2026-04-08)
- ✅ Persistent webhook server via launchd plist (2026-04-08)

*Older completions archived to `/twin/memories/archive/completed_tasks_2026_Q1.md`*
