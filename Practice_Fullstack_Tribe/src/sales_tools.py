from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


class ToolValidationError(ValueError):
    """Raised when a tool receives invalid input."""


@dataclass(frozen=True)
class ToolSpec:
    name: str
    tool_type: str
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]


@dataclass(frozen=True)
class Tool:
    spec: ToolSpec
    run: Callable[[dict[str, Any]], dict[str, Any]]


PRODUCT_CATALOG = {
    "LAPTOP-14": {
        "name": "TribeBook 14",
        "price": 1299.0,
        "stock": 8,
        "reserved": 2,
        "faq": [
            "Ships with a 14-inch display, 16GB RAM, and 512GB SSD.",
            "Includes a one-year standard warranty.",
            "Suitable for office, school, and light development work.",
        ],
    },
    "HEADSET-PRO": {
        "name": "TribeSound Pro",
        "price": 189.0,
        "stock": 24,
        "reserved": 5,
        "faq": [
            "Supports active noise cancellation.",
            "Battery life is up to 30 hours.",
            "Includes USB-C fast charging.",
        ],
    },
    "DOCK-USB-C": {
        "name": "TribeDock USB-C",
        "price": 99.0,
        "stock": 0,
        "reserved": 0,
        "faq": [
            "Supports HDMI, Ethernet, USB-A, and USB-C pass-through.",
            "Works with most USB-C laptops.",
            "Does not include a separate power adapter.",
        ],
    },
}


def _require_string(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolValidationError(f"{key} is required and must be a non-empty string")
    return value.strip()


def _require_positive_int(payload: dict[str, Any], key: str) -> int:
    value = payload.get(key)
    if not isinstance(value, int) or value <= 0:
        raise ToolValidationError(f"{key} is required and must be a positive integer")
    return value


def _get_product(product_id: str) -> dict[str, Any]:
    product = PRODUCT_CATALOG.get(product_id)
    if product is None:
        raise ToolValidationError(f"unknown product_id: {product_id}")
    return product


def search_product_faq(payload: dict[str, Any]) -> dict[str, Any]:
    product_id = _require_string(payload, "product_id")
    question = payload.get("question", "")
    if question is not None and not isinstance(question, str):
        raise ToolValidationError("question must be a string when provided")

    product = _get_product(product_id)
    query = question.lower()
    matches = [
        item
        for item in product["faq"]
        if not query or any(word in item.lower() for word in query.split())
    ]

    return {
        "product_id": product_id,
        "product_name": product["name"],
        "answers": matches or product["faq"][:1],
    }


def estimate_order_total(payload: dict[str, Any]) -> dict[str, Any]:
    product_id = _require_string(payload, "product_id")
    quantity = _require_positive_int(payload, "quantity")
    discount_percent = payload.get("discount_percent", 0)

    if not isinstance(discount_percent, (int, float)) or not 0 <= discount_percent <= 50:
        raise ToolValidationError("discount_percent must be a number from 0 to 50")

    product = _get_product(product_id)
    subtotal = round(product["price"] * quantity, 2)
    discount = round(subtotal * (discount_percent / 100), 2)
    total = round(subtotal - discount, 2)

    return {
        "product_id": product_id,
        "quantity": quantity,
        "currency": "USD",
        "subtotal": subtotal,
        "discount": discount,
        "total": total,
    }


def query_inventory(payload: dict[str, Any]) -> dict[str, Any]:
    product_id = _require_string(payload, "product_id")
    product = _get_product(product_id)
    available = max(product["stock"] - product["reserved"], 0)

    return {
        "product_id": product_id,
        "product_name": product["name"],
        "in_stock": product["stock"],
        "reserved": product["reserved"],
        "available": available,
    }


TOOLS = {
    "search_product_faq": Tool(
        spec=ToolSpec(
            name="search_product_faq",
            tool_type="Information Retrieval",
            description="Retrieve short product information from a mock FAQ knowledge base.",
            input_schema={
                "type": "object",
                "required": ["product_id"],
                "properties": {
                    "product_id": {"type": "string"},
                    "question": {"type": "string"},
                },
            },
            output_schema={
                "type": "object",
                "properties": {
                    "product_id": {"type": "string"},
                    "product_name": {"type": "string"},
                    "answers": {"type": "array", "items": {"type": "string"}},
                },
            },
        ),
        run=search_product_faq,
    ),
    "estimate_order_total": Tool(
        spec=ToolSpec(
            name="estimate_order_total",
            tool_type="Calculation & Code",
            description="Calculate a mock order total for one product and quantity.",
            input_schema={
                "type": "object",
                "required": ["product_id", "quantity"],
                "properties": {
                    "product_id": {"type": "string"},
                    "quantity": {"type": "integer", "minimum": 1},
                    "discount_percent": {"type": "number", "minimum": 0, "maximum": 50},
                },
            },
            output_schema={
                "type": "object",
                "properties": {
                    "product_id": {"type": "string"},
                    "quantity": {"type": "integer"},
                    "currency": {"type": "string"},
                    "subtotal": {"type": "number"},
                    "discount": {"type": "number"},
                    "total": {"type": "number"},
                },
            },
        ),
        run=estimate_order_total,
    ),
    "query_inventory": Tool(
        spec=ToolSpec(
            name="query_inventory",
            tool_type="Structured Query",
            description="Look up stock availability from a mock product inventory table.",
            input_schema={
                "type": "object",
                "required": ["product_id"],
                "properties": {
                    "product_id": {"type": "string"},
                },
            },
            output_schema={
                "type": "object",
                "properties": {
                    "product_id": {"type": "string"},
                    "product_name": {"type": "string"},
                    "in_stock": {"type": "integer"},
                    "reserved": {"type": "integer"},
                    "available": {"type": "integer"},
                },
            },
        ),
        run=query_inventory,
    ),
}


def call_tool(name: str, payload: dict[str, Any]) -> dict[str, Any]:
    tool = TOOLS.get(name)
    if tool is None:
        raise ToolValidationError(f"unknown tool: {name}")
    return tool.run(payload)
