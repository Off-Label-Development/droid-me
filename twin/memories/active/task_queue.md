# Task Queue

## Active Development (May 2026)

### 🚨 Composio Security Incident — MONITOR & RESPOND (2026-05-24)
- [ ] **Check email** — Composio will contact impacted users directly; if no email, likely not affected
- [ ] **GitHub token audit** — Composio revoked all GitHub tokens as precaution; re-auth GitHub connection in Composio dashboard when service restores
- [ ] **Review GitHub activity** — Check Off-Label-Development org and personal account for any unexpected activity in the last 8+ hrs
- [ ] **Check GitHub authorized OAuth apps & PATs** — `github.com/settings/security` — confirm no unfamiliar authorized applications or personal access tokens appeared (do this manually now, no tools needed)
- [ ] **Sweep stale repos** — Off-Label-Development org + personal account stale repos; defer until Composio MCP recovers so twin can review at machine speed
- [ ] **Re-authenticate Composio** — Re-auth all connected accounts (GitHub, Gmail, etc.) once Composio service is restored (auth dashboard now operational)
- [ ] **Monitor status page** — https://status.composio.dev/ — two active incidents remaining: MCP connections, CLI
- **Incident details:** Unauthorized access to internal systems; attacker obtained elevated access via agentic tool chain and executed arbitrary code in their sandbox. GitHub tokens for a small % of users were compromised. Composio has revoked all GitHub tokens proactively.
- **Attack vector confirmed:** Composio internal systems only — SDKs, CLI binary, and supply chain verified safe
- **Current service impact:** MCP connections broken → explains all `Error while communicating with MCP server` errors in logs since May 23 (NOT a code bug)

### 🔧 Composio Tool Instantiation — BLOCKED (pending Composio recovery)
- [ ] Verify MCP connection re-establishes cleanly once Composio resolves their outage
- [ ] If MCP doesn't auto-recover after their fix → then investigate dispatcher.py implementation
- **Root cause:** Composio platform outage (confirmed via status page), NOT a local code issue

### 🔧 Transparency & Observability Fixes — IN PROGRESS
- [ ] Tool call usage reporting — debugging in progress (May 23)
- [ ] Context usage reporting — debugging in progress (May 23)
- **Blocking:** offlabel.dev deployment validation

### 🔧 offlabel.dev — Testing & Deployment — BLOCKED (pending Composio recovery)
- [ ] Resolve deployment issues
- [ ] Validate live site
- **Dependency:** Composio recovery → tool instantiation verified → then re-evaluate write reliability

---

## Backlog / Ideas

### GitHub Issues — Ready to Push (pending Composio fix)
- [ ] `feat: add /context command for twin to query live token usage` → `droid-me` (file: `outputs/github_issues/context_usage_tool_issue.md`)
- [ ] `feat: add score_threshold parameter to qdrant_search tool` → `droid-me` (see `outputs/github_issues/` for full spec)
- [ ] Test suite issue for `offlabel-dev` → needs reformatting before push (file: `outputs/github_issues/offlabel-dev_test_suite_issue.md`)

### Security Runbook — Credential/Authorization Compromise Response (2026-05-25)
- [ ] Draft reusable credential compromise response checklist — see scope in Qdrant / session notes
- Store as `/twin/outputs/runbooks/credential_compromise_response.md`

### Security Best Practices — Credential Hygiene for Agentic Systems (2026-05-25)
- [ ] Audit current credential state
- [ ] Research best practices (OWASP, GitHub docs, MCP security guidance, nanobot/LangGraph docs)
- [ ] Draft best practices document → `/twin/outputs/runbooks/credential_hygiene_best_practices.md`
- [ ] Remediation pass — close gaps in current setup
- **Known gap:** Personal tokens used where agent-scoped tokens should be; inconsistent scope discipline

### Memory Cleanup
- [ ] Remove premature Qdrant entry for Alpaca critical review (ID: `4303b5aa-674b-49ac-8054-10dcd496fc73`) — need delete function or manual DB access

### Telegram Message Handling Enhancement
- [ ] Implement message continuation detection (see `/twin/outputs/technical_specs/telegram_message_continuation_handling.md`)

### Phase 1b Enhancements
- [ ] **Google Drive write operations** — test upload, folder creation, permission management
- [ ] **Calendar search/list** — test "What's on my calendar tomorrow?" workflow
- [ ] **Multi-account support research** — investigate Composio multi-connection architecture
- [ ] **Troubleshooting pattern documentation** — build as real failures occur

### Product Concepts
*Full concept files live in `/twin/outputs/product_concepts/`. Only referenced here.*

- **Individuated State Modeling** — foundational platform primitive; intersects all people-facing products → `outputs/product_concepts/individuated_state_modeling.md`
- **Adaptive Learning & Skill Development Platform** — AI-enhanced general-purpose learning framework → `outputs/product_concepts/adaptive_learning_platform.md`
- **Healthcare / Mental Health Assistant** — partner-aligned, practitioner/client tool → `outputs/product_concepts/healthcare_mental_health_assistant.md`
- **Supply Chain Document Intelligence** — B2B SaaS, document processing and extraction → `outputs/product_concepts/supply_chain_document_intelligence.md`
- **Investment Analytics Framework** — personal-use-first, supports $5M goal; prior Alpaca/Schwab research exists → `outputs/product_concepts/investment_analytics_framework.md`
- **Fidget bracelet / prayer wheel hybrid** — wearable mindfulness concept → `outputs/product_concepts/fidget_bracelet_prayer_wheel.md`

---

## Recently Completed
- ✅ **Memory retrieval validation** (2026-05-25) — 20 queries across 2 rounds, 17/20 (85%) pass rate. Filled 9 Qdrant gaps.
- ✅ **GitHub Issue #1: `/model` command** (2026-05-23) — Merged to Off-Label-Development/droid-me.
- ✅ **Context usage tracking** (~May 2026) — minor update shipped
- ✅ **Tool use tracking** (~May 2026) — minor update shipped
- ✅ **Testing suite complete** (2026-04-17): 5 comprehensive tests, 6 test reports (67KB documentation), travel readiness validated
- ✅ Tier 1 complete: Persistent server, Tailscale Funnel, Docker restart policies, error handling (2026-04-08)

*Older completions archived to `/twin/memories/archive/completed_tasks_2026_Q1.md`*
