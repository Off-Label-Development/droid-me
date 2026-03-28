# Claude Code Setup Guide
### VS Code · Repo-Agnostic · macOS & Windows

---

## Prerequisites

- **OS:** macOS 13+ or Windows 10 v1809+ (Windows requires WSL2 — see below)
    - If macOS, you'll need a terminal profile already created. This can be done easily (see below)
- **VS Code:** v1.85+ — [Download](https://code.visualstudio.com/)
- **Anthropic Account:** Pro, Max, Teams, Enterprise, or Console (API) — [Sign up](https://console.anthropic.com/)

> **Windows users:** Claude Code doesn't run natively on Windows. Open PowerShell as Administrator, run `wsl --install`, restart, then complete all steps below inside the Ubuntu terminal.

---

## Step 0 (May not be necessary) - `zsh` profile setup

Zsh has been the default shell since macOS Catalina (2019), so `.zshrc` is what runs for every new terminal session. It's a plain text file in your home directory (~/.zshrc), which means it's easy to copy, sync via iCloud, or commit to a private dotfiles repo.

To create one if it doesn't exist yet:
```zsh
touch ~/.zshrc
```

Then open and edit it:
```zsh
nano ~/.zshrc
# or
code ~/.zshrc   # opens in VS Code
```

**For portability across devices**, the common pattern is a private GitHub repo called `dotfiles`:
```zsh
~/.dotfiles/
  .zshrc
  .gitconfig
  .claude/
    CLAUDE.md
    settings.json
```

You symlink the files back to your home directory so the repo is the source of truth:
```zsh
ln -sf ~/.dotfiles/.zshrc ~/.zshrc
```
That way a fresh machine setup is just: clone the repo → run your symlinks → done. Your ANTHROPIC_API_KEY export from Step 3 would live in `.zshrc`, which makes this a natural home for that too.

**Caution**: Never commit secrets directly in `.zshrc.` If you go the dotfiles route, either keep the repo private and accept the risk, or use a pattern like:
```zsh
# .zshrc — safe to commit
[ -f ~/.zshrc.local ] && source ~/.zshrc.local
```
Where `~/.zshrc.local` holds actual keys and is never committed.

---

## Step 1 — Install Node.js via nvm

> ⚠️ Don't use `sudo npm install`. Use nvm to avoid permission conflicts.

```bash
# Install nvm
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash

# Reload shell
source ~/.zshrc        # zsh (default macOS)
# OR
source ~/.bashrc       # bash / WSL

# Install Node LTS and set as default
nvm install 22
nvm alias default 22

# Verify
node --version         # v22.x.x
npm --version
```

---

## Step 2 — Install the Claude Code CLI

```bash
npm install -g @anthropic-ai/claude-code

# Verify
claude --version
```

If `claude` isn't found, open a new terminal window (PATH needs a fresh shell).

---

## Step 3 — Authenticate

**Option A — OAuth (recommended for local dev)**

```bash
claude
```

On first launch, a browser window opens to sign into your Anthropic account. After authorizing, a session token is stored locally.

**Option B — API Key (for headless/CI environments)**

1. Generate a key at [console.anthropic.com](https://console.anthropic.com/) → API Keys
2. Add to your shell profile:

```bash
# ~/.zshrc or ~/.bashrc
export ANTHROPIC_API_KEY=sk-ant-your-key-here
```

```bash
source ~/.zshrc   # reload
```

> Never commit your API key to a repo.

---

## Step 4 — Install the VS Code Extension

1. Open VS Code → `Cmd+Shift+X` (macOS) or `Ctrl+Shift+X` (Windows)
2. Search **"Claude Code"** → install the extension by **Anthropic**
3. The **Spark (✦) icon** appears in the Activity Bar — click to open a session

If the icon doesn't appear, run `Developer: Reload Window` from the Command Palette (`Cmd+Shift+P`).

---

## Step 5 — Verify

```bash
claude doctor
```

All checks should be green. Then open a project in VS Code, click the Spark icon, and type something like `What files are in this project?` to confirm the full pipeline works.

---

## Step 6 — Global CLAUDE.md

This file loads at the start of every session across all repos. Create it once:

```bash
mkdir -p ~/.claude && nano ~/.claude/CLAUDE.md
```

Starter template:

```markdown
# Global Claude Code Instructions

## Role
Collaborative technical partner, not an autonomous executor.
Default to plan-first, then code on any non-trivial task.
Ask clarifying questions before making broad changes.

## Workflow
- Summarize what you're about to do before doing it.
- Prefer small, reviewable diffs over large rewrites.
- Never delete or overwrite files without explicit confirmation.
- When uncertain about scope, do less and confirm.

## Communication
- Be concise. Don't restate the problem before answering.
- Flag ambiguity explicitly rather than making silent assumptions.

## Code Standards
- Write self-documenting code; comment only non-obvious logic.
- Prefer explicit over implicit (clear names, no magic numbers).
- Include type hints where the language supports it.
- Do not introduce new dependencies without flagging them first.

## Security
- Never read, log, or expose .env files or credential files.
- Do not write data to disk unless explicitly instructed.

## Git
- Do not stage or commit changes unless explicitly asked.
- Confirm intent before any rebase or reset.

## What NOT to Do
- Do not run package manager commands (pip, npm, etc.) without asking.
- Do not make network requests unless the task requires it.
- Do not auto-accept your own diffs — always present for review.
```

> Keep this file under 200 lines. Add project-specific rules in a repo-level `CLAUDE.md` instead.

---

## Step 7 — Global Settings (Block Secrets)

```bash
nano ~/.claude/settings.json
```

```json
{
  "permissions": {
    "deny": [
      "Read(./.env)",
      "Read(./.env.*)",
      "Read(./secrets/**)",
      "Read(./config/credentials.*)",
      "Read(./**/*.pem)",
      "Read(./**/*.key)"
    ]
  }
}
```

---

## Step 8 — Per-Project Setup

For repo-specific context, add a `CLAUDE.md` at the project root. It layers on top of your global file — cover your stack, build commands, conventions, and anything Claude can't infer from reading the code. Don't repeat global rules.

---

## Quick Reference

| Action | Shortcut / Command |
|---|---|
| Open Claude panel | Spark icon in Activity Bar |
| New session | `Cmd+N` / `Ctrl+N` in panel |
| Reference a file | Type `@filename` in prompt |
| Insert file + line ref | `Option+K` / `Alt+K` |
| Run diagnostic | `claude doctor` |
| Switch model | `/model` |
| Compact context | `/compact` |
| Undo last change | `/rewind` or `Esc Esc` |

---

## Troubleshooting

**`claude: command not found`** — Open a new terminal. If still missing, check that npm's global bin dir is in your PATH: `npm config get prefix`, then add its `/bin` subdir to `~/.zshrc`.

**Extension icon missing** — Run `Developer: Reload Window`. If that fails, reinstall the extension.

**Auth not working** — Run `claude logout` then `claude` again. On WSL/headless, use the API key method.

**`EACCES` permission error** — Don't use `sudo`. Reinstall Node via nvm (Step 1).

**Node version too low** — `nvm install 22 && nvm alias default 22`