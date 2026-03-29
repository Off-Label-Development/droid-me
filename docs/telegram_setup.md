# Week 3 Setup Guide — Telegram + Tailscale Remote Access

## Step 1: Create Telegram Bot (BotFather)

Open Telegram, message [@BotFather](https://t.me/BotFather):

```
/newbot
```

- **Name:** Whatever you want (e.g. "the user Twin")
- **Username:** Must end in `bot` (e.g. `user_twin_bot`)

BotFather gives you a token like `7123456789:AAF...`. Save it.

Then configure the bot:
```
/setdescription    → "the user's digital twin"
/setabouttext      → "Personal AI assistant"
/setcommands       → start - Check twin status
                     status - System info
                     reload - Reload memory and clear history
                     clear - Clear conversation history
                     help - List commands
```

### Get your Telegram User ID

Message [@userinfobot](https://t.me/userinfobot) — it replies with your numeric user ID.
You need this for the allowlist.


## Step 2: Update .env

Add these to your project `.env` file:

```bash
# Telegram
TELEGRAM_BOT_TOKEN=7123456789:AAF...your-token...
TELEGRAM_ALLOWED_USER_ID=123456789    # Your numeric Telegram user ID
TELEGRAM_WEBHOOK_SECRET=              # Generated during setup_webhook.py
```


## Step 3: Install Dependencies

```bash
cd ~/droid-me  # your project root
source .venv/bin/activate
pip install flask httpx
```

(You already have `anthropic`, `python-dotenv`, etc.)


## Step 4: Install Tailscale

### Home machine (macOS)

Tailscale on Mac installs as a GUI app from the App Store or website.

```bash
# The CLI lives inside the app bundle. Add an alias:
echo 'alias tailscale="/Applications/Tailscale.app/Contents/MacOS/Tailscale"' >> ~/.zshrc
source ~/.zshrc

# Sign in (or use the menu bar icon)
tailscale up

# Enable Funnel on port 8443 (background mode — persists after terminal closes)
tailscale funnel --bg 8443

# Verify Funnel is active
tailscale funnel status
```

Funnel gives you a public URL like `https://your-machine.tailnet.ts.net`.
Copy it — you need it for webhook registration.

**macOS notes:**
- No `sudo` needed — the Tailscale app already has system privileges
- Use `--bg` flag so Funnel persists after closing terminal
- Without `--bg`, Funnel stops when you Ctrl+C or close the terminal

**Tailscale Funnel requires:**
- Funnel enabled in your tailnet ACL policy (admin.tailscale.com → Access Controls)
- HTTPS enabled for the node

### Phone

Install Tailscale from App Store / Google Play. Sign in with the same account.
This gives your phone access to your tailnet (for direct Tailscale access, not needed
for Telegram which routes through Funnel).

### Travel laptop

Same as home machine:
```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```


## Step 5: Copy Week 3 Files

```bash
# From wherever you downloaded the files:
cp interfaces/telegram_bot.py  ~/droid-me/twin/interfaces/telegram_bot.py
cp triggers/webhook_server.py  ~/droid-me/twin/triggers/webhook_server.py
cp triggers/setup_webhook.py   ~/droid-me/twin/triggers/setup_webhook.py
```


## Step 6: Start the Webhook Server

Ensure Tailscale Funnel is already running (`tailscale funnel status` should show the port mapping).

Start the twin webhook server:
```bash
cd ~/droid-me
source .venv/bin/activate
python -m twin.triggers.webhook_server
```

You should see:
```
==================================================
  TWIN WEBHOOK SERVER
  Port: 8443
  Telegram secret: configured
==================================================
```

**Note:** The webhook server must stay running for the bot to respond.
During development, keep it in a terminal window. For production,
Week 5 covers setting it up as a persistent service (launchd on macOS).


## Step 7: Register the Webhook

```bash
cd ~/droid-me
source .venv/bin/activate
python -m twin.triggers.setup_webhook
```

It will ask for your Tailscale Funnel URL. Paste it.
It generates a webhook secret — add it to `.env` and restart the webhook server.


## Step 8: Test

### Test 1: Health check
```bash
curl http://localhost:8443/health
# Should return: {"agent": true, "history_length": 0, "status": "ok"}
```

### Test 2: Tailscale Funnel
```bash
curl https://your-machine.tailnet.ts.net:8443/health
# Same response, but via public URL
```

### Test 3: Telegram message
Open Telegram → your bot → send "What's on my calendar today?"

Expected flow:
1. Bot shows typing indicator
2. Twin agent processes message (calls MCP tools if needed)
3. Response appears in Telegram

### Test 4: Phone over cellular
- Turn off WiFi on phone
- Open Telegram → send a message to the bot
- Should work identically (Telegram routes through their servers to your Funnel URL)

### Test 5: Admin commands via Telegram
Send these in Telegram to your bot:
- `/help` — should list available commands
- `/status` — should show agent connected, pending approvals count
- `/clear` — clears conversation history
- `/reload` — reloads memory files, rebuilds system prompt, clears history

### Test 6: Admin commands via curl
```bash
# Clear conversation history
curl -X POST http://localhost:8443/clear

# Reload memory + clear history
curl -X POST http://localhost:8443/reload
```


## Architecture Summary

```
Phone (cellular)
    │
    ▼
Telegram Servers
    │
    ▼ (HTTPS webhook POST)
Tailscale Funnel (:8443)
    │
    ▼
webhook_server.py (Flask)
    │
    ▼ handle_update()
telegram_bot.py (allowlist check → route)
    │
    ▼ handle_message()
twin agent (dispatcher → Claude API → tool loop)
    │
    ▼ (response text)
telegram_bot.py → send_message()
    │
    ▼
Telegram Servers → Phone
```


## Troubleshooting

**Bot doesn't respond:**
- Check webhook: `curl https://api.telegram.org/bot<TOKEN>/getWebhookInfo`
- Check server logs: should show "Telegram update: ..."
- Check Funnel: `tailscale funnel status`
- Is the webhook server still running?

**403 on webhook:**
- `TELEGRAM_WEBHOOK_SECRET` in `.env` doesn't match what was registered
- Make sure it's not still set to a placeholder like `<your-secret-here>`
- Re-run `setup_webhook.py` to re-register with a fresh secret

**Agent errors:**
- Check `.env` has `ANTHROPIC_API_KEY`
- Check Qdrant is running: `curl http://localhost:6333/collections`
- Check Ollama is running: `curl http://localhost:11434/api/tags`

**Conversation gets stale:**
- `/reload` from Telegram to reload memory + clear history
- `/clear` from Telegram to just clear history
- Or restart the webhook server for a full reset

**Tailscale CLI not found (macOS):**
- `tailscale` lives inside the app bundle, not on PATH by default
- Add alias: `alias tailscale="/Applications/Tailscale.app/Contents/MacOS/Tailscale"`
- No `sudo` needed on macOS

**Tailscale Funnel not working:**
- Funnel must be enabled in ACL: admin.tailscale.com → Access Controls
- Add: `"nodeAttrs": [{"target": ["*"], "attr": ["funnel"]}]`
- Check: `tailscale funnel status`
- Use `--bg` flag so it persists: `tailscale funnel --bg 8443`
- Funnel URL has no port — use `https://machine.tailnet.ts.net/health` not `:8443`
