#!/bin/bash
# =============================================================================
# start_webhook.sh — Twin webhook server launcher
#
# PURPOSE:
#   This script is the entry point called by the launchd LaunchDaemon at boot.
#   It does three things before handing off to Python:
#     1. Sources the .env file so all API keys are in the environment
#     2. Activates the project's virtualenv
#     3. Launches the webhook server as a Python module
#
# WHY THIS EXISTS (instead of calling Python directly from the plist):
#   launchd daemons start in a minimal environment — no shell profile, no PATH
#   beyond /usr/bin:/bin, no .env loaded. The EnvironmentVariables key in a
#   plist can inject individual vars, but that means duplicating secrets in two
#   places. This script is the single source of truth: it loads .env once,
#   cleanly, before Python starts. This guarantees secrets are in os.environ
#   before any import runs — including settings.py, which uses load_dotenv()
#   as a belt-and-suspenders measure but can't be relied on for boot-time
#   daemon startup where import order is less controlled.
#
# USAGE:
#   Not called directly. Launched by:
#     /Library/LaunchDaemons/pro.npdana.twin.webhook.plist
#
#   To test manually (should behave identically to daemon):
#     sudo -u nicholasdana /Users/nicholasdana/git/personal/droid-me/start_webhook.sh
# =============================================================================

# ── 1. Absolute paths ────────────────────────────────────────────────────────
# launchd doesn't know ~ or $HOME reliably for daemons. Use full paths always.

PROJECT_ROOT="/Users/nicholasdana/git/personal/droid-me"
VENV_PYTHON="${PROJECT_ROOT}/.venv/bin/python"
ENV_FILE="${PROJECT_ROOT}/.env"
OP_LOG_DIR="${PROJECT_ROOT}/twin/memories/logs"   # twin operational logs (fs_read scope)
ACCESS_LOG_DIR="${PROJECT_ROOT}/twin/logs"         # werkzeug access logs (outside fs_read scope)

# ── 2. Ensure log directories exist ──────────────────────────────────────────
# Python's FileHandlers create these automatically, but pre-creating them here
# ensures the plist's StandardOutPath/StandardErrorPath (which launchd opens
# before Python starts) never silently drop the startup banner.

mkdir -p "${OP_LOG_DIR}"
mkdir -p "${ACCESS_LOG_DIR}"

# ── 3. Verify critical files exist before proceeding ────────────────────────
# Fail fast with a clear message rather than a confusing Python import error.

if [ ! -f "${ENV_FILE}" ]; then
    echo "ERROR: .env file not found at ${ENV_FILE}" >&2
    echo "Twin cannot start without API keys. Create .env and reload the daemon." >&2
    exit 1
fi

if [ ! -f "${VENV_PYTHON}" ]; then
    echo "ERROR: Python venv not found at ${VENV_PYTHON}" >&2
    echo "Run: cd ${PROJECT_ROOT} && python -m venv .venv && pip install -r requirements.txt" >&2
    exit 1
fi

# ── 4. Source the .env file ───────────────────────────────────────────────────
# `set -a` causes every variable defined after it to be auto-exported to the
# environment, which is what `export KEY=value` does manually. This means
# sourcing the .env file (which contains KEY=value lines without `export`)
# correctly exports everything into the environment Python will inherit.
# `set +a` turns this behavior off after sourcing so we don't accidentally
# export unintended variables from the rest of this script.

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

# ── 5. Confirm a critical key loaded (sanity check, not security) ────────────
# If ANTHROPIC_API_KEY is still empty after sourcing, something is wrong with
# the .env file. Exit clearly rather than starting a broken agent.

if [ -z "${ANTHROPIC_API_KEY}" ]; then
    echo "ERROR: ANTHROPIC_API_KEY is empty after sourcing .env" >&2
    echo "Check that .env contains: ANTHROPIC_API_KEY=sk-ant-..." >&2
    exit 1
fi

# ── 6. Set working directory ─────────────────────────────────────────────────
# Python's path arithmetic in settings.py walks up from __file__, so working
# directory doesn't affect module resolution. But Flask and any relative path
# references benefit from starting in the project root.

cd "${PROJECT_ROOT}" || exit 1

# ── 7. Launch the webhook server ─────────────────────────────────────────────
# -m twin.triggers.webhook_server runs the module as __main__, identical to
# how you'd invoke it manually from the terminal. Python's logging module
# writes twin.* events to twin/memories/logs/webhook.log and werkzeug HTTP
# access logs to twin/logs/webhook_access.log. The startup banner below
# (echo lines) still goes to the plist's StandardOutPath as a fallback.

echo "Starting twin webhook server at $(date)"
echo "Project root: ${PROJECT_ROOT}"
echo "Python: ${VENV_PYTHON}"

exec "${VENV_PYTHON}" -m twin.triggers.webhook_server