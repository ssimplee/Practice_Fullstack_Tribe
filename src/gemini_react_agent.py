from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from src.sales_tools import TOOLS, ToolValidationError, call_tool


GEMINI_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"

SYSTEM_PROMPT = """
You are a sales digital employee.
Help customers with product FAQ lookup, inventory checks, and price estimates.

Use the available tools when the answer needs product data, stock data, or calculation.
After each tool result, decide whether another tool is needed.
Return a concise final answer for the customer.

For classroom ReAct visibility, do not reveal private chain-of-thought. Instead, use brief
labels such as "I will check inventory" or "I will calculate the total" when explaining tool use.
""".strip()


class GeminiAgentSetupError(RuntimeError):
    """Raised when the Gemini-backed agent cannot be configured."""


def build_gemini_tool_specs() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "name": tool.spec.name,
            "description": tool.spec.description,
            "parameters": tool.spec.input_schema,
        }
        for tool in TOOLS.values()
    ]


def _api_key() -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise GeminiAgentSetupError(
            "GEMINI_API_KEY is not set. In PowerShell, run: "
            '$env:GEMINI_API_KEY="your_api_key_here"'
        )
    return key


def _post_interaction(payload: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        GEMINI_INTERACTIONS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-goog-api-key": _api_key(),
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise GeminiAgentSetupError(f"Gemini API request failed: {error.code} {detail}") from error
    except urllib.error.URLError as error:
        raise GeminiAgentSetupError(f"Gemini API request failed: {error.reason}") from error


def _find_function_calls(interaction: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        step
        for step in interaction.get("steps", [])
        if step.get("type") == "function_call" and step.get("name")
    ]


def _text_output(interaction: dict[str, Any]) -> str:
    if interaction.get("output_text"):
        return str(interaction["output_text"]).strip()

    chunks: list[str] = []
    for step in interaction.get("steps", []):
        for content in step.get("content", []):
            if content.get("type") == "text" and content.get("text"):
                chunks.append(str(content["text"]))
    return "\n".join(chunks).strip()


def _run_local_tool(function_call: dict[str, Any]) -> dict[str, Any]:
    name = function_call["name"]
    arguments = function_call.get("arguments") or {}

    if not isinstance(arguments, dict):
        return {
            "ok": False,
            "error": "invalid arguments from model: expected an object",
        }

    try:
        return {
            "ok": True,
            "result": call_tool(name, arguments),
        }
    except ToolValidationError as error:
        return {
            "ok": False,
            "error": str(error),
        }


def _user_input(text: str) -> dict[str, Any]:
    return {
        "type": "user_input",
        "content": [{"type": "text", "text": text}],
    }


def run_agent(user_request: str, max_iterations: int = 5) -> str:
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash").strip() or "gemini-3.5-flash"
    tools = build_gemini_tool_specs()
    history: list[dict[str, Any]] = [_user_input(f"{SYSTEM_PROMPT}\n\nCustomer request: {user_request}")]

    interaction = _post_interaction(
        {
            "model": model,
            "store": False,
            "input": history,
            "tools": tools,
        }
    )

    for iteration in range(1, max_iterations + 1):
        function_calls = _find_function_calls(interaction)
        if not function_calls:
            return _text_output(interaction) or "No final answer was returned."

        history.extend(interaction.get("steps", []))

        for function_call in function_calls:
            print(f"\nReAct iteration {iteration}")
            print(f"Action: {function_call['name']}({json.dumps(function_call.get('arguments') or {})})")
            observation = _run_local_tool(function_call)
            print(f"Observation: {json.dumps(observation, indent=2)}")

            history.append(
                {
                    "type": "function_result",
                    "name": function_call["name"],
                    "call_id": function_call.get("id"),
                    "result": [{"type": "text", "text": json.dumps(observation)}],
                }
            )

        interaction = _post_interaction(
            {
                "model": model,
                "store": False,
                "input": history,
                "tools": tools,
            }
        )

    return "Stopped because the agent reached the tool-call iteration limit."
