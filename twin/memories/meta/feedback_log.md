# Feedback Log

*Record corrections and "not like that, like this" moments here.*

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

---

## Template
- **Date:**
- **What happened:**
- **Correction:**
- **Pattern to remember:**
