# tools/composio_add_toolkit.py
from composio import Composio
from dotenv import load_dotenv
import os

load_dotenv('.env')
composio = Composio(api_key=os.getenv("COMPOSIO_API_KEY"))
session = composio.create(user_id="the user")

toolkit = input("Toolkit to add: ")
connection_request = session.authorize(toolkit)
print(f"Visit: {connection_request.redirect_url}")
input("Press Enter after OAuth...")
connected = connection_request.wait_for_connection()
print(f"✓ Connected: {connected.id}")

print(f"\nMCP URL:     {session.mcp.url}")
print(f"MCP Headers: {session.mcp.headers}")
print(f"\nExisting .env value:")
print(f"COMPOSIO_MCP_URL={os.getenv('COMPOSIO_MCP_URL')}")
print(f"\nMatch: {session.mcp.url == os.getenv('COMPOSIO_MCP_URL')}")