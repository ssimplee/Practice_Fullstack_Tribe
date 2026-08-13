"""Qwen-backed ReAct Agent.

Replaces the previous Gemini backend with Qwen3-VL-8B via the SZU Smart
Computing Center OpenAI-compatible endpoint.

Implements the ReAct core loop (PPT Slide 18 + Slide 51 Step 3):
    Thought -> Action -> Observation -> (repeat) -> Final Answer

Uses text-based ReAct (PPT-specified output format): the model outputs JSON
with fields {thought, action, action_input} or {thought, final_answer}.
This works with any chat model regardless of native function-calling support.

The previous Gemini implementation is backed up as gemini_react_agent.py.bak.
"""
from __future__ import annotations

import json
import re
from typing import Any

import requests
import urllib3

from config import AGENT_CONFIG, LLM_CONFIG
from src.sales_tools import TOOLS, ToolValidationError, call_tool

# Suppress InsecureRequestWarning for internal CA endpoints
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class QwenAgentSetupError(RuntimeError):
    """Raised when the Qwen-backed agent cannot be configured."""


# ------------------------------------------------------------------
# System prompt (maps to PPT "LLM Brain" + ReAct workflow)
# ------------------------------------------------------------------
SYSTEM_PROMPT = """You are a sales digital employee for the Tribe e-commerce platform.
Help customers with product FAQ lookup, inventory checks, and price estimates.

Available tools:
{tool_descriptions}

ReAct workflow: Thought -> Action -> Observation -> (repeat) -> Final Answer

Output format (STRICT JSON, one object per turn):
- When you need to call a tool, respond with:
  {"thought": "brief reasoning about what to do", "action": "tool_name", "action_input": {"param": "value"}}
- When you have enough information to answer, respond with:
  {"thought": "brief reasoning", "final_answer": "your answer to the customer"}

Rules:
- Output ONLY the JSON object, no extra text before or after.
- Call exactly ONE tool per turn.
- "action_input" must be a JSON object matching the tool's parameters.
- If a tool returns an error, analyze it in "thought" and decide the next step.
- For write operations (pricing), confirm the intent before calling.
""".strip()


def _build_tool_descriptions() -> str:
    """Build human-readable tool descriptions for the system prompt."""
    lines: list[str] = []
    for tool in TOOLS.values():
        spec = tool.spec
        params = ", ".join(
            f'{k}: {v.get("type", "any")}' for k, v in spec.input_schema.get("properties", {}).items()
        )
        lines.append(f"- {spec.name}({params}): {spec.description}")
    return "\n".join(lines)


def _api_key() -> str:
    key = str(LLM_CONFIG["api_key"])
    if not key:
        raise QwenAgentSetupError(
            "QWEN_API_KEY is not set. Either set it in a .env file at the project root, "
            "or in PowerShell run: $env:QWEN_API_KEY=\"your_api_key_here\""
        )
    return key


def _chat_url() -> str:
    """Build the full chat completions URL from base_url + endpoint."""
    base = str(LLM_CONFIG["base_url"]).rstrip("/")
    endpoint = str(LLM_CONFIG["endpoint"])
    return f"{base}{endpoint}"


def _post_chat(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """Send a chat completion request to the Qwen OpenAI-compatible endpoint.

    Maps to PPT "Tool Mechanism" -> LLM invocation.
    Uses requests with custom headers (the SZU nginx gateway requires a
    non-Python User-Agent and Connection: close).
    """
    payload = {
        "model": str(LLM_CONFIG["model"]),
        "messages": messages,
        "max_tokens": 1024,
        "stream": False,
    }

    headers = {
        "Authorization": f"Bearer {_api_key()}",
        "Content-Type": "application/json",
        "User-Agent": "curl/8.0",
        "Connection": "close",
    }

    try:
        resp = requests.post(
            _chat_url(),
            headers=headers,
            json=payload,
            timeout=int(LLM_CONFIG["timeout"]),
            verify=False,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.HTTPError as error:
        detail = error.response.text if error.response is not None else ""
        raise QwenAgentSetupError(f"Qwen API request failed: {error.response.status_code} {detail}") from error
    except requests.exceptions.RequestException as error:
        raise QwenAgentSetupError(f"Qwen API request failed: {error}") from error


def _extract_content(response: dict[str, Any]) -> str:
    """Extract the assistant's text content from an OpenAI-compatible response."""
    choices = response.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    return str(message.get("content") or "").strip()


def _parse_react_json(text: str) -> dict[str, Any]:
    """Parse the model's JSON output with fallback tolerance.

    Maps to PPT ReAct Step 1-2: extract Thought and decide Action.
    Tries strict JSON first, then extracts a fenced JSON block.
    """
    # Try direct JSON parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting a fenced code block ```json ... ```
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Try extracting the first {...} block
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    # Fallback: treat the whole text as a final answer
    return {"thought": "Could not parse structured output", "final_answer": text}


def _run_local_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Execute a tool locally and return a structured result.

    Maps to PPT ReAct Step 3 (Action) with boundary validation
    (PPT: "Validate at the boundary").
    """
    if name not in TOOLS:
        return {"ok": False, "error": f"Unknown tool: {name}"}

    if not isinstance(arguments, dict):
        return {"ok": False, "error": "invalid arguments: expected a JSON object"}

    try:
        return {"ok": True, "result": call_tool(name, arguments)}
    except ToolValidationError as error:
        return {"ok": False, "error": str(error)}


def run_agent(user_request: str, max_iterations: int | None = None) -> str:
    """Run the ReAct loop for a single customer request.

    Maps to PPT Slide 51 Step 3 (Core Loop):
    Thought -> Action -> Observation -> repeat until Final Answer.

    Args:
        user_request: The customer's natural-language request.
        max_iterations: Tool-call limit (defaults to AGENT_CONFIG["max_iterations"]).

    Returns:
        The final answer string.
    """
    model = str(LLM_CONFIG["model"])
    # Default to AGENT_CONFIG value when caller does not override
    if max_iterations is None:
        max_iterations = int(AGENT_CONFIG["max_iterations"])

    # Build system prompt with tool descriptions (PPT: dynamic prompt filling)
    system_prompt = SYSTEM_PROMPT.replace("{tool_descriptions}", _build_tool_descriptions())

    # Short-term memory: conversation history (PPT: Short-term Memory)
    # Sliding window enforced conceptually by max_iterations
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_request},
    ]

    # ReAct core loop: Thought -> Action -> Observation -> (repeat) -> Final Answer
    # Maps to PPT Slide 18 ReAct Agent Loop (5 steps) + Slide 51 Step 3
    for iteration in range(1, max_iterations + 1):
        # Call the LLM (PPT: LLM Brain produces next Thought + Action)
        response = _post_chat(messages)
        assistant_text = _extract_content(response)

        # Parse the structured ReAct output (PPT ReAct Step 1-2: Thought + Decide)
        parsed = _parse_react_json(assistant_text)
        thought = str(parsed.get("thought", "")).strip()

        # Step 2 - Decide: check if a final answer is ready (PPT ReAct Step 2)
        if "final_answer" in parsed:
            print(f"\nReAct iteration {iteration}")
            print(f"Thought: {thought}")
            print(f"Final Answer: {parsed['final_answer']}")
            return str(parsed["final_answer"])

        # Step 3 - Action: extract tool call (PPT ReAct Step 3)
        action = str(parsed.get("action", "")).strip()
        action_input = parsed.get("action_input") or {}

        # Append the assistant's raw output to memory for the next round
        messages.append({"role": "assistant", "content": assistant_text})

        print(f"\nReAct iteration {iteration}")
        # Step 1 - Thought: display reasoning (PPT ReAct Step 1)
        thought_label = thought or f"Need to call {action} for more information"
        print(f"Thought: {thought_label}")

        # Step 3 - Action: call the tool with structured parameters
        print(f"Action: {action}({json.dumps(action_input)})")

        # Step 4 - Observation: execute tool and add result to memory
        observation = _run_local_tool(action, action_input)
        print(f"Observation: {json.dumps(observation, indent=2)}")

        # Append observation to memory as a user message (tool result feedback)
        messages.append(
            {
                "role": "user",
                "content": f"Observation: {json.dumps(observation)}",
            }
        )

        # Step 5 - Repeat: loop continues with updated memory (PPT ReAct Step 5)

    return "Stopped because the agent reached the tool-call iteration limit."
