from __future__ import annotations

from src.gemini_react_agent import GeminiAgentSetupError, run_agent


def main() -> None:
    print("Gemini-backed Sales ReAct Agent")
    print("Try: Is HEADSET-PRO available and how much for 2 with 5% discount?")
    print("Type q to quit.")

    while True:
        user_request = input("\nCustomer request: ").strip()
        if user_request.lower() == "q":
            break
        if not user_request:
            continue

        try:
            final_answer = run_agent(user_request)
        except GeminiAgentSetupError as error:
            print(f"\nSetup error: {error}")
            break

        print("\nFinal Answer:")
        print(final_answer)


if __name__ == "__main__":
    main()
