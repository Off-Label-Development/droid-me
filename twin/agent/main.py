"""Twin agent — main entry point.

Week 1 deliverable: CLI conversation loop that loads working memory,
routes to the right model, and maintains multi-turn context.

The agent loop lives in one function (run_conversation) so it can
be replaced by LangGraph later without touching tools or memory.
"""

import sys

from twin.agent.dispatcher import ModelClient, ModelTier, route_task
from twin.agent.system_prompt import build_system_prompt
from twin.config.settings import ANTHROPIC_API_KEY


def run_conversation() -> None:
    """Main conversation loop.

    Loads working memory once at start, then loops:
      user input → route model → call API → print response → repeat

    This entire function is the "agent loop" that LangGraph would
    replace. Keep it self-contained.
    """
    # ── Preflight checks ────────────────────────────────────────
    if not ANTHROPIC_API_KEY:
        print("ERROR: ANTHROPIC_API_KEY not set. Copy .env.example to .env and add your key.")
        sys.exit(1)

    client = ModelClient()

    # ── Load context once at start ──────────────────────────────
    print("Loading working memory...")
    system_prompt = build_system_prompt(include_memory=True)
    print(f"System prompt loaded ({len(system_prompt)} chars)")

    # ── Conversation state ──────────────────────────────────────
    messages: list[dict] = []

    print("\n" + "=" * 60)
    print("  TWIN AGENT — CLI Mode")
    print("  Type 'quit' or 'exit' to end. 'clear' to reset context.")
    print("=" * 60 + "\n")

    while True:
        # ── Get user input ──────────────────────────────────────
        try:
            user_input = input("the user > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit"):
            print("Goodbye.")
            break
        if user_input.lower() == "clear":
            messages.clear()
            print("[Context cleared]")
            continue
        if user_input.lower() == "reload":
            system_prompt = build_system_prompt(include_memory=True)
            print(f"[Working memory reloaded ({len(system_prompt)} chars)]")
            continue

        # ── Route to model ──────────────────────────────────────
        # For now, everything goes to Sonnet. Task-based routing
        # will be refined as usage patterns emerge.
        model = ModelTier.SONNET

        # ── Build message and call API ──────────────────────────
        messages.append({"role": "user", "content": user_input})

        try:
            response = client.chat(
                messages=messages,
                system=system_prompt,
                model=model,
            )
        except Exception as e:
            print(f"\n[API Error: {e}]\n")
            messages.pop()  # Remove failed user message
            continue

        # ── Extract and display response ────────────────────────
        assistant_text = ""
        for block in response.content:
            if block.type == "text":
                assistant_text += block.text

        if assistant_text:
            messages.append({"role": "assistant", "content": assistant_text})
            print(f"\nTwin > {assistant_text}\n")
        else:
            print("\n[No text response received]\n")

        # ── Show token usage ────────────────────────────────────
        if response.usage:
            print(
                f"  [{response.model} | "
                f"in: {response.usage.input_tokens} | "
                f"out: {response.usage.output_tokens}]"
            )
            print()


def main() -> None:
    """Entry point."""
    run_conversation()


if __name__ == "__main__":
    main()
