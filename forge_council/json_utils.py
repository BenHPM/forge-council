"""JSON extraction utilities for parsing LLM responses."""

from __future__ import annotations

import json
import re
from typing import Any

__all__ = ["extract_json", "extract_response_text"]


def extract_response_text(response: Any) -> str:
    """Extract text content from an Anthropic API response."""
    texts = []
    for block in response.content:
        if hasattr(block, "text"):
            texts.append(block.text)
        elif hasattr(block, "thinking"):
            texts.append(block.thinking)
    return "\n".join(texts) if texts else "[empty response]"


def extract_json(text: str) -> dict[str, Any]:
    """Extract a JSON object from LLM response text.

    Handles:
    - Plain JSON:  {"key": "value"}
    - Markdown fenced:  ```json\n{"key": "value"}\n```
    - Markdown fenced (no lang):  ```\n{"key": "value"}\n```
    - JSON with surrounding prose
    """
    # Try code block first
    if "```" in text:
        blocks = re.findall(r"```(?:json)?\s*([\s\S]*?)```", text)
        for block in blocks:
            block = block.strip()
            if block.startswith("{"):
                try:
                    return json.loads(block)
                except json.JSONDecodeError:
                    continue

    # Try to find a JSON object in the raw text
    match = re.search(r'\{[\s\S]*?\}', text)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Last resort: try the whole text
    return json.loads(text)
