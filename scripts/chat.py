"""Interactive terminal chat interface for testing the Casagrand AI Sales Assistant."""

import asyncio
import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ai.orchestrator import AIOrchestrator
from app.database.connection import close_db_pool, init_db_pool


async def main():
    pool = await init_db_pool()
    orch = AIOrchestrator(pool=pool)

    print("\n" + "=" * 55)
    print("  Casagrand AI Sales Assistant — Interactive Chat")
    print("  Type 'exit' or 'quit' to end the session.")
    print("=" * 55 + "\n")

    history = []
    try:
        while True:
            try:
                user_msg = input("\nYou: ").strip()
            except (EOFError, KeyboardInterrupt):
                break

            if not user_msg:
                continue
            if user_msg.lower() in ["exit", "quit", "q"]:
                print("\nEnding session. Vanakkam and have a great day!")
                break

            print("\nAI is thinking...")
            result = await orch.handle_turn(
                incoming_message=user_msg,
                conversation_history=history,
            )

            reply = result.get("reply", "")
            print(f"\nAI: {reply}")

            tools = result.get("tool_calls_executed", [])
            if tools:
                print(f"   [Tools used: {', '.join(tools)}]")

            history.append({"role": "user", "content": user_msg})
            history.append({"role": "assistant", "content": reply})

    finally:
        await close_db_pool()


if __name__ == "__main__":
    asyncio.run(main())
