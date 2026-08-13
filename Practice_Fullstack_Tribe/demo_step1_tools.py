from __future__ import annotations

from pprint import pprint

from src.sales_tools import TOOLS, ToolValidationError, call_tool


def show_tool_specs() -> None:
    print("STEP 1: Tool specifications")
    print("=" * 32)
    for tool in TOOLS.values():
        print(f"\nName: {tool.spec.name}")
        print(f"Type: {tool.spec.tool_type}")
        print(f"Description: {tool.spec.description}")
        print("Input schema:")
        pprint(tool.spec.input_schema, sort_dicts=False)
        print("Output schema:")
        pprint(tool.spec.output_schema, sort_dicts=False)


def show_successful_tool_calls() -> None:
    print("\n\nSuccessful tool-call demo")
    print("=" * 32)
    examples = [
        ("search_product_faq", {"product_id": "HEADSET-PRO", "question": "battery life"}),
        ("estimate_order_total", {"product_id": "HEADSET-PRO", "quantity": 3, "discount_percent": 10}),
        ("query_inventory", {"product_id": "HEADSET-PRO"}),
    ]

    for name, payload in examples:
        print(f"\nAction: {name}({payload})")
        print("Observation:")
        pprint(call_tool(name, payload), sort_dicts=False)


def show_error_handling() -> None:
    print("\n\nError-handling demo")
    print("=" * 32)
    try:
        call_tool("estimate_order_total", {"product_id": "HEADSET-PRO", "quantity": 0})
    except ToolValidationError as error:
        print("Invalid call rejected:")
        print(error)


if __name__ == "__main__":
    show_tool_specs()
    show_successful_tool_calls()
    show_error_handling()
