"""Configuration module.

Loads environment variables from a .env file (if present) and exposes
centralized settings for the LLM and the Agent runtime.

LLM backend: Qwen (OpenAI-compatible endpoint at SZU Smart Computing Center).
Previous Gemini config is backed up as config.py.gemini.bak for rollback.
"""
from __future__ import annotations

import os

from dotenv import load_dotenv

# Load variables from .env into os.environ. No-op if the file is missing,
# so explicit env vars (e.g. CI) still work.
load_dotenv()


# ------------------------------------------------------------------
# LLM configuration (maps to PPT "LLM Brain")
# Backend: Qwen3-VL-8B via SZU Smart Computing Center (OpenAI-compatible API)
# ------------------------------------------------------------------
LLM_CONFIG: dict[str, object] = {
    "model": os.getenv("QWEN_MODEL", "qwen3-vl-8b").strip() or "qwen3-vl-8b",
    "api_key": os.getenv("QWEN_API_KEY", "").strip(),
    "base_url": os.getenv("QWEN_BASE_URL", "https://model.ai.szu.edu.cn/v1").strip()
    or "https://model.ai.szu.edu.cn/v1",
    "endpoint": "/chat/completions",
    "timeout": 90,
}


# ------------------------------------------------------------------
# Agent configuration (maps to PPT Slide 29 "Engineering Safeguards")
# ------------------------------------------------------------------
AGENT_CONFIG: dict[str, object] = {
    "max_iterations": 10,       # Tool call limit to prevent infinite loops
    "timeout_seconds": 30,      # Per-call timeout protection
    "enable_audit_log": True,   # Audit logging for debugging & compliance
    "max_memory_turns": 10,     # Short-term memory sliding window
}
