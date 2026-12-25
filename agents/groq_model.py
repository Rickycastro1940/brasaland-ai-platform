"""The Groq chat model shared by the inventory agent and supplier approval."""

from __future__ import annotations

import os

# Groq shut down llama-3.3-70b-versatile for free and developer accounts on
# 2026-08-16 and names this model as a replacement.
# https://console.groq.com/docs/deprecations
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


def groq_model() -> str:
    """``GROQ_MODEL`` when it is set and not blank, otherwise the default."""
    return os.getenv("GROQ_MODEL", "").strip() or DEFAULT_GROQ_MODEL
