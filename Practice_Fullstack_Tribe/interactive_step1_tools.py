from __future__ import annotations

from pprint import pprint

from src.sales_tools import TOOLS, ToolValidationError, call_tool


def prompt_int(label: str) -> int:
    while True:
        raw_value = input(f"{label}: ").strip()
        try:
            return int(raw_value)
        except ValueError:
            print("Please enter a whole number.")


def prompt_float(label: str, default: float = 0) -> float:
    raw_value = input(f"{label} [{default}]: ").strip()
    if not raw_value:
        return default
    try:
        return float(raw_value)
    except ValueError:
        print("Invalid number, using default.")
        return default


def choose_tool() -> str | None:
    tool_names = list(TOOLS)
    print("\nChoose a sales tool:")
    for index, name in enumerate(tool_names, start=1):
        tool = TOOLS[name]
        print(f"{index}. {name} ({tool.spec.tool_type})")
    print("q. Quit")

    choice = input("> ").strip().lower()
    if choice == "q":
        return None
    if not choice.isdigit() or not 1 <= int(choice) <= len(tool_names):
        print("Unknown choice.")
        return ""
    return tool_names[int(choice) - 1]


def collect_payload(tool_name: str) -> dict[str, object]:
    if tool_name == "search_product_faq":
        return {
            "product_id": input("product_id: ").strip(),
            "question": input("question: ").strip(),
        }

    if tool_name == "estimate_order_total":
        return {
            "product_id": input("product_id: ").strip(),
            "quantity": prompt_int("quantity"),
            "discount_percent": prompt_float("discount_percent", 0),
        }

    if tool_name == "query_inventory":
        return {
            "product_id": input("product_id: ").strip(),
        }

    raise ToolValidationError(f"unknown tool: {tool_name}")


def main() -> None:
    print("Interactive Step 1 Sales Tool Demo")
    print("Try product IDs: LAPTOP-14, HEADSET-PRO, DOCK-USB-C")

    while True:
        tool_name = choose_tool()
        if tool_name is None:
            break
        if not tool_name:
            continue

        payload = collect_payload(tool_name)
        print("\nObservation:")
        try:
            pprint(call_tool(tool_name, payload), sort_dicts=False)
        except ToolValidationError as error:
            print(f"Tool error: {error}")


if __name__ == "__main__":
    main()
