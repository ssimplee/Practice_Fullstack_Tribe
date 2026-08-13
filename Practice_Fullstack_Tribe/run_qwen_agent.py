"""Interactive runner for the Qwen-backed ReAct Agent.

Replaces run_gemini_agent.py. The Gemini runner is backed up as
run_gemini_agent.py.bak for rollback.
"""
from __future__ import annotations

from src.qwen_react_agent import QwenAgentSetupError, run_agent


BANNER = """
Qwen-backed Sales ReAct Agent (SZU Smart Computing Center)
Backend: Qwen3-VL-8B via OpenAI-compatible endpoint
Try: Is HEADSET-PRO available and how much for 2 with 5% discount?
Type q to quit.
""".strip()


def main() -> None:
    print(BANNER)
    print()
    while True:
        try:
            user_request = input("Customer request: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not user_request:
            continue
        if user_request.lower() == "q":
            break

        try:
            final_answer = run_agent(user_request)
            print()
            print(f"Final Answer:\n{final_answer}")
        except QwenAgentSetupError as error:
            print(f"\nSetup error: {error}")
        print()


if __name__ == "__main__":
    main()
