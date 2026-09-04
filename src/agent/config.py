"""Centralized model configuration for the ADK agent(s) in this project."""

from __future__ import annotations

import os

# Matches google.adk.agents.LlmAgent.DEFAULT_MODEL in the installed ADK
# version, kept explicit here so it's easy to see and override.
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash"


def get_model_name() -> str:
    """Return the Gemini model name to use, from env or the project default."""
    return os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
