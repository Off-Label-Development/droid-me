# Stage 1 — Nanobot Local Install & Smoke Test Runbook

**Date:** <!-- YYYY-MM-DD -->  
**Operator:** Nicholas Dana  
**Pinned commit:** `nanobot-ai @ git+https://github.com/HKUDS/nanobot.git@631fdb4a46dda2f44754e78d704109c3cafe8d70`  
**Model:** `claude-sonnet-4-6` (pinned)  
**Status:** <!-- PASS / FAIL / IN PROGRESS -->

---

## Pre-flight Checklist

- [ ] UV venv active (`source .venv/bin/activate`)
- [ ] Scoped `.env` present with `ANTHROPIC_API_KEY` and `TELEGRAM_BOT_TOKEN`
- [ ] Scoped GitHub PAT configured (one test repo, Contents + Issues read/write only)
- [ ] Docker services running: Qdrant (port 6333), Ollama (port 11434)
- [ ] Telegram test bot token confirmed via @BotFather

---

## Step 1 — Start Nanobot Daemon

**Command:**
```bash
# From nano-droid project root
source .venv/bin/activate
python -m nanobot
```

**Expected:** Daemon starts without error, logs show polling established.

**Actual:**
<!-- Fill in during execution -->

**Errors / surprises:**
<!-- Fill in during execution -->

---

## Step 2 — Verify Telegram Bot Response

**Action:** Send a plain-text message to the bot via Telegram.

**Test message:** `Hello — are you receiving?`

**Expected:** Bot responds with a text reply within 30 seconds.

**Actual:**
<!-- Fill in during execution -->

**Time to first response (s):**
<!-- Fill in during execution -->

---

## Step 3 — Execute One Tool Call (Read-Only)

**Tool target:** `qdrant_search` or `fs_read` — autonomous trust level.

**Test prompt:** `Search your memory for information about the Endeavor Evaluation Framework.`

**Expected:** Tool call executes, result is visible in the bot reply.

**Actual:**
<!-- Fill in during execution -->

**Tool called:**
<!-- Fill in during execution -->

**Result surfaced in reply:** <!-- YES / NO -->

---

## Step 4 — Smoke Test Result

| Check | Result |
|-------|--------|
| Daemon starts without error | <!-- PASS / FAIL --> |
| Telegram message received and responded to | <!-- PASS / FAIL --> |
| Tool call completes and result surfaces in reply | <!-- PASS / FAIL --> |
| **Overall** | <!-- PASS / FAIL --> |

---

## Errors & Unexpected Behaviours

<!-- Document any errors, unexpected behaviours, or config surprises encountered -->

---

## Config Surprises

<!-- Document anything that differed from the expected configuration -->

---

## Next Steps

If **PASS**, proceed to Spike 3 — HuggingFace Provider Quality Eval:

- Confirm this runbook is saved with a final PASS status before starting Spike 3.
- Populate the Spike 3 env vars in `/home/runner/work/droid-me/droid-me/.env.example`
  / `.env`:
  - `SPIKE3_TEST_SCOPE=baseline` for the Sonnet baseline run first
  - `HF_API_KEY` for HuggingFace `nemotron-3-ultra`
  - `OLLAMA_API_KEY` or `OLLAMA_TOKEN` for Ollama Cloud candidates
  - Optional overrides: `HF_MODELS`, `OLLAMA_MODELS`, `SPIKE3_OUTPUT_DIR`
- Run the baseline before the candidate sweep:

```bash
SPIKE3_TEST_SCOPE=baseline python -m twin.agent.eval_runner
SPIKE3_TEST_SCOPE=candidates python -m twin.agent.eval_runner
```

<!-- If FAIL: document the failure mode, do NOT proceed to Spike work, file a separate bug issue -->

---

## Upload to Google Drive

After completing this runbook, upload to `nano-droid-spikes/stage1/`:

```bash
python tools/drive_upload.py smoke twin/outputs/runbooks/nanobot_local_install.md
```
