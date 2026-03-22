# Friction Log

*This becomes the requirements document for Phase 1b (June 1 checkpoint).*

## Template

### Entry [DATE]
- **Situation:** What were you trying to do?
- **Friction:** What couldn't the twin do?
- **Root Cause:** Invocation-only? Missing tool? Memory gap? Model limitation?
- **Would 1b solve this?** Yes/No/Partially — how?
- **Severity:** Minor annoyance / Workflow blocker / Capability gap

---

### Entry 2026-03-21 — MCP Output Token Limit
- **Situation:** Asking the twin to perform multi-step tasks (e.g., multiple file operations, batch processing)
- **Friction:** MCP tool responses silently truncate at 4096 output tokens, causing apparent task completion with no actual work done
- **Root Cause:** MCP protocol limitation - output token cap with no error surfaced to user
- **Would 1b solve this?** Partially — explicit step-by-step reporting pattern in system prompt, chunked operations for batch work
- **Severity:** Workflow blocker (creates false confidence in task completion)

### Entry 2026-03-21 — No Error Visibility in CLI
- **Situation:** Testing MCP tools, debugging twin behavior, verifying task execution
- **Friction:** No structured logging or error reporting — unclear when calls succeed vs. fail silently, debugging requires manual code inspection
- **Root Cause:** Phase 1a minimal build - basic conversation loop only, no logging infrastructure
- **Would 1b solve this?** Yes — structured logging to file + Telegram error notifications for failures
- **Severity:** Workflow blocker (debugging is blind without visibility into tool execution)
