# tools/composio_auth.py
from composio import Composio
from dotenv import load_dotenv
import os

load_dotenv('.env')

composio = Composio(api_key=os.getenv("COMPOSIO_API_KEY"))

# Create a session for the user
session = composio.create(user_id="the user-twin")

# Authenticate each toolkit
for toolkit in [
    "v0",
    "github",
    "gmail",
    "googlecalendar",
    "googledrive",
    ]:
    print(f"\nAuthenticating {toolkit}...")
    connection_request = session.authorize(toolkit)
    print(f"Visit: {connection_request.redirect_url}")
    input("Press Enter after completing OAuth in browser...")
    connected = connection_request.wait_for_connection()
    print(f"✓ {toolkit} connected: {connected.id}")

# Get MCP URL
print(f"\nMCP URL: {session.mcp.url}")
print(f"MCP Headers: {session.mcp.headers}")
print("\nAdd to .env:")
print(f"COMPOSIO_MCP_URL={session.mcp.url}")