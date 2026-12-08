# Session 4 — Cost & Viability Analysis

**Date:** March 5, 2026  
**Scope:** Validate $45-120/month estimate, model routing framework, free tier audit, infrastructure costs, go/no-go  
**Status:** In progress

---

## Box 1: Claude API Cost Model

### Current Pricing (March 2026, per 1M tokens)

| Model | Input | Output | Long Context (>200K) | Batch API |
|-------|-------|--------|---------------------|-----------|
| **Opus 4.6** | $5.00 | $25.00 | $10/$37.50 | 50% off |
| **Sonnet 4.5/4.6** | $3.00 | $15.00 | $6/$22.50 | 50% off |
| **Haiku 4.5** | $1.00 | $5.00 | N/A (200K max) | 50% off |

**Key change since Session 2.1:** Opus 4.5/4.6 is 67% cheaper than Opus 4.1 ($15/$75). The original $45-120/month estimate was anchored to legacy pricing.

**Optimization levers:**
- **Prompt caching:** Cache reads cost 10% of base input price. System prompts and memory context are highly cacheable — estimated 30-40% reduction on input token costs.
- **Batch API:** 50% discount for non-urgent workloads (e.g., weekly research digests, file indexing).
- **Extended thinking:** Billed as output tokens. Only needed for deep reasoning tasks — not typical at L1-L2.

---

### Task Profiles & Token Estimates

Estimates assume: ~2K system prompt, ~1K memory context loaded per call. These are included in input totals below.

| Task | Frequency | Input/Call | Output/Call | Model | Monthly Tokens (In/Out) |
|------|-----------|-----------|-------------|-------|------------------------|
| **Morning briefing** | Daily (30/mo) | ~6K | ~1K | Sonnet | 180K / 30K |
| **Research query** | 3-5/day (100/mo) | ~9K | ~2K | Sonnet (80%) + Opus (20%) | 900K / 200K |
| **Code review** | 1-2/day (40/mo) | ~8K | ~2K | Sonnet (80%) + Opus (20%) | 320K / 80K |
| **Email/message draft** | 2-3/day (75/mo) | ~4K | ~0.5K | Haiku (50%) + Sonnet (50%) | 300K / 37.5K |
| **Research digest** | Weekly (4/mo) | ~20K | ~3K | Sonnet (batch) | 80K / 12K |
| **File processing** | 5/week (20/mo) | ~10K | ~2K | Sonnet (batch) | 200K / 40K |
| **GitHub events** | 3/week (12/mo) | ~3K | ~1K | Sonnet | 36K / 12K |
| **Direct invocations** | ~2/day (60/mo) | ~5K | ~1.5K | Sonnet (70%) + Opus (30%) | 300K / 90K |
| **Routing/classification** | Per-request overhead (~340/mo) | ~0.5K | ~0.1K | Haiku | 170K / 34K |

---

### Monthly Cost Projections

#### Scenario A: Conservative (Light L1 usage — getting started)
~50% of projected task volume, mostly Sonnet + Haiku

| Model | Input Tokens | Output Tokens | Input Cost | Output Cost | Total |
|-------|-------------|---------------|------------|-------------|-------|
| Opus 4.6 | 150K | 50K | $0.75 | $1.25 | $2.00 |
| Sonnet 4.5 | 800K | 180K | $2.40 | $2.70 | $5.10 |
| Haiku 4.5 | 250K | 50K | $0.25 | $0.25 | $0.50 |
| **Subtotal** | | | | | **$7.60** |
| Prompt caching (-30% input) | | | -$1.02 | — | **-$1.02** |
| Batch discount (digests, indexing) | | | | | **-$0.40** |
| **Total** | | | | | **~$6/month** |

#### Scenario B: Moderate (Target L2 usage — twin earning its keep)
Full projected volume, Opus for ~20% of complex tasks

| Model | Input Tokens | Output Tokens | Input Cost | Output Cost | Total |
|-------|-------------|---------------|------------|-------------|-------|
| Opus 4.6 | 350K | 120K | $1.75 | $3.00 | $4.75 |
| Sonnet 4.5 | 1.5M | 350K | $4.50 | $5.25 | $9.75 |
| Haiku 4.5 | 400K | 70K | $0.40 | $0.35 | $0.75 |
| **Subtotal** | | | | | **$15.25** |
| Prompt caching (-30% input) | | | -$2.00 | — | **-$2.00** |
| Batch discount | | | | | **-$0.60** |
| **Total** | | | | | **~$13/month** |

#### Scenario C: Heavy (Aspirational — deep daily use across all domains)
2x moderate volume, more Opus routing (~35%), extended thinking on complex tasks

| Model | Input Tokens | Output Tokens | Input Cost | Output Cost | Total |
|-------|-------------|---------------|------------|-------------|-------|
| Opus 4.6 | 900K | 350K | $4.50 | $8.75 | $13.25 |
| Sonnet 4.5 | 2.5M | 600K | $7.50 | $9.00 | $16.50 |
| Haiku 4.5 | 600K | 120K | $0.60 | $0.60 | $1.20 |
| Extended thinking (Opus) | — | 200K | — | $5.00 | $5.00 |
| **Subtotal** | | | | | **$35.95** |
| Prompt caching (-30% input) | | | -$3.78 | — | **-$3.78** |
| Batch discount | | | | | **-$1.00** |
| **Total** | | | | | **~$31/month** |

---

### Model Routing Heuristic

```
ROUTING DECISION TREE (implemented in Python dispatcher)

1. Is this a classification, routing, or simple extraction task?
   → YES: Haiku 4.5
   
2. Does this require deep reasoning, architecture decisions, 
   strategy, or multi-step analysis?
   → YES: Opus 4.6
   
3. Does this require extended thinking (formal proofs, 
   complex debugging, novel problem-solving)?
   → YES: Opus 4.6 + extended thinking enabled
   
4. Is this a scheduled batch job (digest, indexing)?
   → YES: Sonnet 4.5 via Batch API (50% off)

5. Everything else:
   → Sonnet 4.5 (default workhorse)
```

**Expected model mix at L2 steady state:**
- Haiku: ~15% of requests (routing, classification, simple drafts)
- Sonnet: ~65% of requests (daily workhorse)
- Opus: ~20% of requests (complex reasoning, strategy, architecture)

**Cost distribution at moderate usage:**
- Haiku contributes ~5% of spend
- Sonnet contributes ~64% of spend
- Opus contributes ~31% of spend

The 80/20 rule applies: Opus handles 20% of requests but drives ~31% of cost. This is acceptable — those are the highest-value tasks where quality matters most.

---

### Revision to Session 2.1 Estimate

| Estimate | Source | Range |
|----------|--------|-------|
| **Original (Session 2.1)** | Based on Opus 4.1 pricing ($15/$75) | $45-120/month |
| **Revised (Session 4)** | Based on current 4.5/4.6 pricing | **$6-31/month** |

The Claude API component of the twin is **60-75% cheaper than originally projected.** This significantly improves the viability picture and gives substantial budget headroom for scaling usage or adding capabilities.

---

## Box 2: Free Tier Audit

### Tavily — 1,000 Credits/Month

**Credit costs by operation:**
- Basic search: 1 credit
- Advanced search: 2 credits
- Basic extract (per 5 URLs): 1 credit
- Advanced extract (per 5 URLs): 2 credits
- Map (per 10 pages): 1 credit
- Crawl: mapping cost + extraction cost combined

**Important:** Credits don't roll over. Unused credits expire at month-end. PAYG overage is opt-in at $0.008/credit — you won't be charged unless you explicitly enable it.

**Projected monthly usage at L2 steady state:**

| Activity | Frequency | Credits/Each | Monthly Credits |
|----------|-----------|-------------|----------------|
| Research queries (basic search) | 80/month | 1 | 80 |
| Research queries (advanced search) | 20/month | 2 | 40 |
| Morning briefing news scan | 30/month | 1 | 30 |
| Weekly research digest (advanced + extract) | 4/month | 2 + 4 = 6 | 24 |
| Deep-dive extracts (5 URLs each) | 10/month | 1-2 | 15 |
| Technology scouting | 8/month | 2 | 16 |
| Ad-hoc lookups | ~30/month | 1 | 30 |
| **Total** | | | **~235 credits** |

**Verdict: Comfortably within free tier.** At ~235 credits/month, usage is under 25% of the 1,000 credit allowance. Even doubling research intensity to heavy daily use lands around 470 credits — still under 50%. The efficient pattern (basic search first, extract only when needed) keeps credit burn low.

**SearXNG upgrade trigger:** When monthly usage consistently exceeds ~800 credits for 2+ months, or if privacy concerns about queries routing through Tavily's cloud escalate. At current projections, this is unlikely during Phase 1a. Budget $0/month for web search.

---

### Composio — Rate-Limited, Not Volume-Capped

**Updated free tier limits (from Composio pricing page, March 2026):**

| Metric | Free | Paid ($29/mo) |
|--------|------|---------------|
| Tool calls | 1,000/hour (100/min) | 100,000/hour (5,000/min) |
| Premium tool calls | 100/hour | 10,000/hour |
| Infra limits | 1,000/min | 10,000/min |

**Key insight:** Composio's free tier is **rate-limited, not volume-capped.** There's no monthly total limit — you can make up to 1,000 calls/hour indefinitely. The constraint is burst capacity, not cumulative usage. Some sources also cite ~20K calls/month for hobby users, but the rate limit is the operative constraint for the twin.

**Premium tools** (search APIs, code execution, web scraping, AI inference) have a tighter 100/hour cap. GitHub, Gmail, and Google Drive operations are standard (non-premium) tool calls.

**Projected monthly usage at L2 steady state:**

| Service | Operations | Frequency | Monthly Calls |
|---------|-----------|-----------|---------------|
| **GitHub** | List PRs, read files, create issues, PR comments | ~3-5/day | 100-150 |
| **Gmail** | Draft emails, read inbox, search | ~3-5/day | 100-150 |
| **Google Drive** | Read/list files, search docs | ~1-2/day | 30-60 |
| **Total** | | | **~230-360** |

**Peak hour analysis:** Even in a productive sprint, the twin is unlikely to make more than 20-30 Composio calls in any single hour. The 1,000/hour rate limit is ~30-50x headroom over realistic peak usage.

**Verdict: Free tier is more than adequate.** The twin's usage pattern is low-frequency, spread across the day — the polar opposite of the burst patterns that rate limits are designed to catch. No need to budget for the $29/month paid tier in Phase 1a.

---

### Free Tier Summary

| Service | Free Tier | Projected Usage | Headroom | Budget Impact |
|---------|-----------|----------------|----------|---------------|
| **Tavily** | 1,000 credits/month | ~235 credits | ~4x | $0/month |
| **Composio** | 1,000 calls/hour (rate limit) | ~12-15 calls/hour peak | ~70x | $0/month |
| **Qdrant** | Self-hosted (Docker) | N/A | Unlimited | $0 (infra only) |
| **Filesystem MCP** | Self-hosted | N/A | Unlimited | $0 |
| **Ollama** | Self-hosted | N/A | Unlimited | $0 (infra only) |

**All external free tiers hold for Phase 1a.** Total external service cost: **$0/month.** The only recurring cost is Claude API usage ($6-31/month from Box 1) and infrastructure (Box 3).

---

## Box 3: Infrastructure Cost — Self-Hosted vs. VPS

### Home Server Cost Model

Assumptions: Small form factor PC or repurposed workstation running Docker (Qdrant, Ollama, Python orchestrator, Telegram bot). Denver, CO electricity at **$0.16/kWh**.

**Power consumption estimates:**

| Component | Idle (W) | Avg Load (W) | Notes |
|-----------|---------|--------------|-------|
| Home server (SFF/NUC) | 15-25 | 40-80 | Depends on hardware; Ollama embedding spikes on indexing |
| UPS overhead | 5-8 | 5-8 | Efficiency loss (~10%) |
| **Total** | **20-33** | **45-88** |

The twin is mostly idle — embedding generation and Qdrant queries happen in brief bursts. Realistic 24/7 average: **~35W**.

**Monthly electricity cost:**
- 35W × 24h × 30 days = 25.2 kWh/month
- 25.2 kWh × $0.16/kWh = **~$4/month**

**UPS amortization:**
- Decent UPS (APC 600-850VA): ~$80-120
- Lifespan: ~3-5 years (battery replacement ~$30 every 2-3 years)
- Amortized: **~$3/month**

**Maintenance time:**
- Updates, Docker management, occasional troubleshooting: ~1-2 hours/month
- At any reasonable value of the user's time, this is real cost — but also learning/skill-building that transfers to consulting work

**Total home server cost: ~$7/month** (electricity + UPS amortization), plus 1-2 hours of maintenance time.

---

### VPS Alternative — Equivalent Spec Comparison

The twin needs: 4-8GB RAM (Qdrant + Ollama + Python), 2-4 vCPUs, 40-80GB SSD, low bandwidth.

| Provider | Plan | Spec | Monthly Cost | Notes |
|----------|------|------|-------------|-------|
| **Hetzner CX32** | Shared vCPU | 4 vCPU, 8GB RAM, 80GB SSD | ~€7.50 (~$8) | Post-April 2026 pricing (+30-37%) |
| **Hetzner CAX21** | ARM shared | 4 vCPU, 8GB RAM, 80GB SSD | ~€7 (~$7.50) | ARM — Ollama compatible, energy efficient |
| **Hetzner CCX13** | Dedicated vCPU | 2 vCPU, 8GB RAM, 80GB SSD | ~€15 (~$16) | Guaranteed performance, no noisy neighbor |
| **DigitalOcean Basic** | Shared vCPU | 2 vCPU, 4GB RAM, 80GB SSD | $24/month | 4GB may be tight for Ollama + Qdrant |
| **DigitalOcean Basic** | Shared vCPU | 4 vCPU, 8GB RAM, 160GB SSD | $48/month | Comfortable spec but pricey |

**Hetzner note:** Prices are increasing 30-37% effective April 1, 2026. Pre-increase pricing is even cheaper, but the post-increase figures are what matters for ongoing budgeting.

---

### Head-to-Head: Self-Hosted vs. VPS

| Dimension | Home Server | VPS (Hetzner CX32) |
|-----------|-------------|---------------------|
| **Monthly cost** | ~$7 | ~$8 |
| **Upfront cost** | $0 (existing hardware) or $200-500 (NUC/SFF) | $0 |
| **Data sovereignty** | Full — everything stays local | Data on Hetzner servers (EU) |
| **Travel reliability** | Depends on power + internet uptime | 99.99% SLA |
| **Maintenance** | You handle OS, Docker, networking | You handle OS, Docker (no hardware) |
| **Latency** | Local = fast for Qdrant queries | Network hop for all operations |
| **Ollama performance** | Full hardware access, potential GPU | Shared CPU only (no GPU on cheap VPS) |
| **Scalability** | Hardware-limited | Resize in minutes |
| **Risk** | Power outage, ISP outage, hardware failure | Provider outage (rare) |

### Decision: Confirm Self-Hosted

**Rationale:** At nearly identical monthly cost (~$7 vs ~$8), self-hosting wins on data sovereignty, Ollama performance (local hardware, potential GPU access), and zero dependency on a third party. The main risk — unreliability during April-May travel — is mitigated by Tailscale + UPS + systemd, which are already in the build plan.

**VPS as contingency:** If the home server proves unreliable during travel (power outages, ISP issues), spinning up a Hetzner CAX21 as a fallback takes <10 minutes and costs ~$7.50/month. The entire Docker Compose stack is portable by design. This is a reversible decision with minimal switching cost.

**Budget for infrastructure: ~$7/month** (self-hosted, confirmed).

---

## Box 4: Phase 1-3 Cost Trajectory & Break-Even

### Phase 1a: Revised Monthly Cost (Current — Through June 2026)

| Component | Conservative | Moderate (Target) | Heavy |
|-----------|-------------|-------------------|-------|
| Claude API | $6 | $13 | $31 |
| Tavily | $0 | $0 | $0 |
| Composio | $0 | $0 | $0 |
| Infrastructure (self-hosted) | $7 | $7 | $7 |
| **Total** | **$13/month** | **$20/month** | **$38/month** |

**vs. Original estimate: $45-120/month → Revised: $13-38/month (71-68% reduction)**

The dramatic reduction is driven entirely by the Opus 4.5/4.6 price drop (67% cheaper than 4.1) and free tiers holding across all external services.

---

### Phase 1b: What Changes at June+ (If Triggered)

Phase 1b adds a daemon framework (nanobot or equivalent) for L3 autonomy. Cost deltas:

| New Component | Estimated Cost | Notes |
|---------------|---------------|-------|
| Daemon framework | $0 | Open source, self-hosted |
| Increased API usage (proactive tasks) | +$10-25/month | Twin initiates work unprompted — more API calls |
| Possible paid Tavily tier | +$0-30/month | Only if proactive research burns >1K credits |
| Possible paid Composio tier | $0 | Rate limit still sufficient unless burst patterns change |
| Additional infrastructure (RAM/storage) | +$0-5/month | Daemon + framework may need more resources |

**Phase 1b projected: $25-70/month**

The jump is moderate because the daemon itself is free — the cost increase comes from the twin doing *more work* autonomously (more API calls, more searches). This is a good cost increase: you're paying more because the twin is delivering more value.

---

### Phase 2: L3 Autonomy + Multi-Channel (Late 2026+)

| New Component | Estimated Cost | Notes |
|---------------|---------------|-------|
| Multi-channel adapters (Slack, Discord, email) | $0-10/month | Composio covers most; some may need dedicated servers |
| Increased API volume (3-5x Phase 1a) | +$30-80/month | Multi-channel = more interactions across more surfaces |
| Paid Tavily or SearXNG migration | $0-5/month | SearXNG self-hosted = $0; Tavily paid = $30 |
| Monitoring/observability | $0-15/month | LangSmith free tier or self-hosted logging |
| VPS addition (if multi-channel needs uptime) | $0-16/month | May complement home server for 99.99% uptime |
| LangGraph or orchestration framework | $0 | Open source |

**Phase 2 projected: $50-150/month**

Phase 2 is where costs scale meaningfully — but primarily because API consumption grows with multi-channel presence and proactive behavior. Infrastructure stays cheap.

---

### Phase 1-3 Cost Trajectory Summary

| Phase | Timeline | Monthly Cost | Cumulative (6 mo) | Key Driver |
|-------|----------|-------------|-------------------|------------|
| **1a** | Mar-Jun 2026 | $13-38 | $78-228 | Claude API (Sonnet-heavy) |
| **1b** | Jun-Sep 2026 | $25-70 | $228-648 | Daemon adds proactive API calls |
| **2** | Oct 2026+ | $50-150 | $528-1,548 | Multi-channel, 3-5x volume |

At the moderate estimate, **Year 1 total: ~$400-600.** This is remarkably affordable for a personal AI system.

---

### Break-Even Analysis

**The question:** At what cognitive offload value does the twin pay for itself?

**Approach:** Value the twin's output at the user's effective hourly rate — what that time would be worth if applied to consulting, development, or business-building.

| the user's Time Value | Basis |
|-------------------|-------|
| **$75/hr** | Conservative consulting rate (junior data science consulting) |
| **$125/hr** | Mid-range (data science + ML engineering consulting) |
| **$200/hr** | Premium (specialized biotech analytics, architecture advisory) |

**Phase 1a target: 3-5 hours/week cognitive offload**

| Scenario | Monthly Offload | Time Value @ $125/hr | Twin Cost | Net Value | ROI |
|----------|----------------|---------------------|-----------|-----------|-----|
| Conservative (3 hrs/wk) | 12 hrs | $1,500 | $20 | **$1,480** | 75x |
| Target (4 hrs/wk) | 16 hrs | $2,000 | $20 | **$1,980** | 100x |
| Aspirational (5 hrs/wk) | 20 hrs | $2,500 | $38 | **$2,462** | 65x |

**Even at the most conservative estimate** (3 hours/week at $75/hr), the twin generates $900/month of time value against $20/month of cost — a **45x return.**

**Break-even threshold:** The twin pays for itself if it saves **~10 minutes per week** at $125/hr. That's one email draft, one research query, or one code review. Everything beyond that is pure ROI.

**The real insight:** At $13-38/month, cost is not a meaningful decision factor. The twin's value is almost entirely gated by *how effectively you use it*, not by what it costs to run. The build-time investment (~20-30 hours) is the actual cost — and that breaks even in the first 1-2 weeks of active twin usage.

---

### Build-Time Investment Break-Even

| Investment | Hours | Value @ $125/hr |
|------------|-------|-----------------|
| Sessions 0-4 (research) | ~12 hrs | $1,500 |
| Build (Weeks 1-5) | ~25 hrs | $3,125 |
| **Total investment** | **~37 hrs** | **$4,625** |

At 4 hours/week offload ($2,000/month value), the entire research + build investment breaks even in **~2.3 months of active use.** After that, it's pure compounding value — the twin gets better as memory accumulates, and the time saved compounds into consulting hours, business development, and personal bandwidth.

---

## Box 5: Go/No-Go Checkpoint

### Cost Surprise Audit

| Question | Finding | Surprise? |
|----------|---------|-----------|
| Does the $45-120/month estimate hold? | **No — it's dramatically better.** Revised to $13-38/month. | ✅ Positive surprise |
| Any hidden API costs? | Extended thinking bills as output tokens — but only relevant for Opus deep-reasoning tasks. Manageable. | No |
| Do free tiers hold? | Tavily: 4x headroom. Composio: 70x headroom on rate limit. Both confirmed adequate. | No |
| Infrastructure cost? | ~$7/month self-hosted, a former employertially equal to cheapest VPS. | No |
| Any cost cliffs ahead? | Hetzner +30-37% April 1 (VPS contingency only — doesn't affect self-hosted). Composio/Tavily pricing stable. | Low risk |
| Build-time investment? | ~37 hours total (research + build). Breaks even in ~2.3 months. | No |

**No cost surprises that change the plan.** Every number came in better than projected.

---

### Decisions Requiring Revisit?

| Decision | Revisit Needed? | Notes |
|----------|----------------|-------|
| Architecture (Claude-native Phase 1a) | ❌ No | Cost validation strengthens the case |
| Memory (Memory Tool + Qdrant + Ollama) | ❌ No | All self-hosted, $0 marginal cost |
| MCP servers (5-slot framework) | ❌ No | Free tiers confirmed for all external services |
| Orchestration (Python + cron) | ❌ No | No cost component |
| Remote access (Telegram + Tailscale) | ❌ No | Both free |
| Self-hosted deployment | ❌ No | Confirmed vs. VPS — equal cost, better sovereignty |
| Model routing (Haiku/Sonnet/Opus) | ❌ No | Heuristic defined, cost-optimal at current pricing |
| Phase 1b deferral to June 1 | ❌ No | Cost trajectory shows Phase 1b adds only $10-30/month — affordable when triggered |

**No decisions need revisiting.** Sessions 1-3 architecture holds.

---

### Go / No-Go

**GO. Green light to build.**

The cost and viability picture is unambiguously positive:

1. **Monthly cost is trivial.** $13-38/month for Phase 1a — less than a single meal out. Cost is not a meaningful constraint on this project.

2. **Free tiers cover all external services.** $0/month for Tavily, Composio, Qdrant, Filesystem, Ollama. The only recurring cost is Claude API usage + electricity.

3. **Break-even is near-instant.** 10 minutes/week of saved time covers the entire monthly cost. The 3-5 hr/week target delivers 45-100x ROI.

4. **Phase trajectory is affordable.** Even Phase 2 at full multi-channel L3 autonomy ($50-150/month) is well within budget for a tool generating $2,000+/month in time value.

5. **No cost cliffs or surprises.** The pricing environment actually improved since Session 2.1 due to Opus 4.5/4.6 cost reduction.

6. **Build investment breaks even in ~2.3 months.** The 37-hour research + build investment is the real cost — and it's modest for the compounding value it creates.

---

### Updated Budget Summary (Replaces Session 2.1 Estimate)

| Phase | Monthly Range | Primary Cost Driver |
|-------|-------------|-------------------|
| **Phase 1a** (Mar-Jun 2026) | **$13-38/month** | Claude API (Sonnet 65%, Opus 20%, Haiku 15%) |
| **Phase 1b** (Jun+ if triggered) | **$25-70/month** | +Proactive autonomous API calls |
| **Phase 2** (Late 2026+) | **$50-150/month** | +Multi-channel, 3-5x API volume |

---

## Session 4 Complete

**Status:** All five boxes checked. No blockers identified.

```
Session 0 (complete)     → Problem space, frameworks, research plan         ✓
Session 1 (complete)     → Landscape survey, 130+ solutions mapped          ✓
Session 2.1 (complete)   → Phase 1a memory architecture locked              ✓
Session 2.2 (complete)   → Phase 1b deferred, strategy revised              ✓
Session 3 (complete)     → Autonomy & tooling — full implementation plan    ✓
Session 4 (complete)     → Cost & viability — validated, green light        ✓
  → BUILD (Week 1 active, Mar 3-9)
```

### What Happens Next

Session 4 was the final research session before the original Session 5 (Synthesis). With the build already underway (Week 1 active), the synthesis function is now served by the accumulated Session 3 implementation plan + this cost validation. A formal Session 5 is optional — the implementation plan from Session 3 (v2 + v3 patches) *is* the bridge document.

**Immediate next steps (Week 1, already in progress):**
1. Python agent with Claude API connection
2. Working memory file structure
3. Basic conversation loop
4. Model routing dispatcher (Haiku/Sonnet/Opus heuristic from Box 1)

**Key reference documents for build:**
- Session 3 — Autonomy & Tooling Implementation Plan (v2) + v3 patches (master build plan)
- Session 4 — Cost & Viability Analysis (this document — budget, routing heuristic, free tier limits)
- Session 3.2 — MCP Integration Tiers (Composio setup reference)
- Session 3.3 — Web Search MCP Evaluation (Tavily setup reference)