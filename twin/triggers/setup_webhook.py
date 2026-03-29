"""
Setup helper — register Telegram webhook and verify connectivity.

Run this AFTER:
    1. BotFather token is in .env
    2. Tailscale Funnel is serving port 8443
    3. webhook_server.py is running

Usage:
    python -m twin.triggers.setup_webhook

    # Or with custom URL:
    python -m twin.triggers.setup_webhook https://your-machine.tailnet.ts.net:8443/telegram
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from twin.interfaces.telegram_bot import register_webhook, get_webhook_info, send_message
from twin.config.settings import TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_USER_ID


async def main():
    if not TELEGRAM_BOT_TOKEN:
        print("ERROR: TELEGRAM_BOT_TOKEN not set in .env")
        sys.exit(1)

    # Check args for custom webhook URL
    if len(sys.argv) > 1:
        webhook_url = sys.argv[1]
    else:
        # Default: prompt for Tailscale Funnel URL
        print("Enter your Tailscale Funnel URL (e.g. https://machine.tailnet.ts.net:8443):")
        base_url = input("> ").strip().rstrip("/")
        webhook_url = f"{base_url}/telegram"

    # Generate a webhook secret if not already set
    secret = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    if not secret:
        import secrets
        secret = secrets.token_hex(32)
        print(f"\nGenerated webhook secret (add to .env):")
        print(f"  TELEGRAM_WEBHOOK_SECRET={secret}")

    print(f"\nRegistering webhook: {webhook_url}")
    result = await register_webhook(webhook_url, secret_token=secret)
    print(f"Result: {result}")

    print(f"\nVerifying webhook info...")
    info = await get_webhook_info()
    print(f"Current webhook: {info}")

    # Send a test message if user ID is configured
    if TELEGRAM_ALLOWED_USER_ID:
        chat_id = int(TELEGRAM_ALLOWED_USER_ID)
        print(f"\nSending test message to chat {chat_id}...")
        await send_message(chat_id, "🟢 Twin webhook registered successfully.")
        print("Check Telegram for the test message.")
    else:
        print("\nTELEGRAM_ALLOWED_USER_ID not set — skipping test message.")
        print("Set it in .env to your Telegram user ID.")


if __name__ == "__main__":
    asyncio.run(main())
