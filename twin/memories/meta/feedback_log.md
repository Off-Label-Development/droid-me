# Feedback Log

*Record corrections and "not like that, like this" moments here.*

## 2026-04-17 — Multiple email account handling required
**What happened:** During travel testing and infrastructure validation, identified need for multi-account email operations. Current Composio Gmail connection is single-account only.

**Challenge identified:**
- Single Gmail connection tied to one account (primary)
- Cannot execute email actions across multiple accounts (personal, work, ventures)
- Use cases requiring multi-account support:
  - Separate personal vs. professional correspondence
  - Venture-specific email management (builder.npdana.pro, consulting)
  - W-2 work email (Elephas) separate from personal
- Current workaround: Manual account switching (not sustainable)
- Composio may support multiple connections per toolkit, but not yet configured/tested

**Proposed solution:**
- Research Composio multi-connection support (per-app, per-account)
- If supported: Configure multiple Gmail connections with account identifiers
- Command pattern: `/email list --account personal` or `/email draft --from work@email.com`
- Alternative: Account selection prompt when email action initiated ("Which account?")
- Account context stored in session or user preferences

**Implementation considerations:**
- Connection management: How to authenticate multiple accounts without confusion?
- Default account behavior: Primary account vs. explicit selection required?
- Calendar integration: Multiple Google Calendar accounts likely needed too
- Scope: Phase 1b or Phase 2 feature (not blocking travel, but important for full productivity)

**Pattern to remember:**
- Single-account assumption won't scale for multi-venture workflow
- Email actions should prompt for account selection if ambiguous
- Connection management is infrastructure concern (authentication, token storage)
- Multi-account support applies to calendar, drive, potentially GitHub orgs too

**Status:** Friction log item captured, no immediate action required (travel-ready without this feature)

---

## 2026-04-16 — No runtime model routing (Haiku/Sonnet/Opus)
**What happened:** Research task identified as needing Opus-level reasoning. Discovered current architecture has no mechanism to switch models at runtime or route tasks to appropriate cognitive tier.

**Challenge identified:**
- Model selection is fixed at session start (no dynamic routing)
- No API to dispatch subtasks to different models (Haiku/Sonnet/Opus)
- Cannot triage requests by complexity and route accordingly
- Tech preferences specify model tiers (Haiku: simple tasks, Sonnet: workhorse, Opus: deep reasoning) but no runtime implementation
- Manual workaround: start new session with different model selection

**Proposed solution:**
- Telegram command for model switching: `/model opus`, `/model sonnet`, `/model haiku`
- Leverage existing `/reload` pattern (command handling + agent reinitialization proven)
- Start with clean slate context reset (simpler), add preservation later if needed
- Estimated implementation: ~1.5 hours (30-60min code, 15-30min testing)

**Implementation sketch:**
```python
# Wire into telegram handler
def handle_model_switch(model_name: str):
    valid_models = {
        'haiku': 'claude-haiku-4-5-20251001',
        'sonnet': 'claude-sonnet-4-5-20250929', 
        'opus': 'claude-opus-4-6'
    }
    agent.model = valid_models[model_name.lower()]
    agent.reset_conversation()
    return f"Switched to {model_name}. Context reset."
```

**Pattern to remember:**
- Phase 1a has single-model-per-session limitation
- Dynamic model routing is Phase 1b/2 feature
- Telegram command pattern can bridge gap for manual model selection
- Start simple (clean slate), add sophistication (context preservation) only if friction emerges

**Status:** GitHub Issue #1 created (Off-Label-Development/droid-me), awaiting implementation

---

## 2026-03-31 — Telegram message length limits causing premature processing
**What happened:** User sent long multi-part message via Telegram. Twin processed the first chunk immediately (after message split) without waiting for complete input, then documented research prematurely before user could review/refine.

**Challenge identified:**
- Telegram has max message length limits (~4096 characters) that automatically split long messages
- Twin's message handler processes each chunk as a complete message
- No mechanism to detect "message continues..." or wait for user signal that input is complete
- Result: Twin acts on partial context, may misinterpret intent or jump ahead to execution before user finishes providing instructions

**Correction applied:**
- User explicitly requested UNDO of documentation actions
- Added task to remove premature Qdrant entry (ID: 4303b5aa-674b-49ac-8054-10dcd496fc73)
- User will refine research before final documentation

**Pattern to remember:**
- For long/complex Telegram inputs, wait for explicit "execute" or "document this" signal from user
- Consider adding "Draft mode: Should I proceed with documentation?" prompt when detecting potentially incomplete instructions
- Don't assume "complete thought" based on message boundary alone
- When in doubt, ask "Is there more?" before taking irreversible actions (documentation, external communications)

**Status:** Task queue item exists for message continuation detection feature (technical spec written)

---

## 2026-03-30 — Multi-step workflows via Telegram
**What happened:** Week 4 planning surfaced untested capability — complex multi-turn workflows through Telegram interface

**Challenge identified:** 
- Telegram integration validated for basic messages only
- Complex scenarios untested: research → summarize, calendar check → draft email, GitHub search → update issue
- Unknown: error recovery, dependency handling, context preservation across turns
- Risk: travel deadline (Apr 6) means no easy fixes if it breaks on the road

**Action taken:**
- Added friction log item to track multi-step workflow challenges
- Refocused Week 4 from generic "documentation review" to capability validation and edge case testing

**Pattern to remember:** 
- "Works in demo" ≠ "works in real use"
- Test done-when conditions before calling something complete
- Friction logs should capture capability gaps, not just UX annoyances

**Status:** ✅ RESOLVED — Multi-step workflows validated via Runbook 4 testing (2026-04-17): Pattern 1 (research) and Pattern 3 (GitHub) both PASSED

---

## Template
- **Date:**
- **What happened:**
- **Correction:**
- **Pattern to remember:**
