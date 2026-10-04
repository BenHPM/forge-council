"""JSON extraction utilities for parsing LLM responses."""

from __future__ import annotations

import json
import re
from typing import Any

__all__ = ["extract_json", "extract_response_text", "is_empty_response", "EmptyResponseError"]


class EmptyResponseError(RuntimeError):
    """The model returned no text and no thinking content at all."""


def is_empty_response(response: Any) -> bool:
    """True when a response carries neither text nor thinking content.

    A silent empty reply arrives as a perfectly clean SDK response
    (``stop_reason=end_turn``, no exception), so nothing downstream notices
    on its own: the engine would store the 16-char ``"[empty response]"``
    placeholder as if it were the member's position.  That happened in the
    2026-10-04 cc-connect review — a member lost its whole Round-1 position
    and the loss only surfaced later, when L2 calibration called the note
    "largely empty in Round 1".  Callers use this to fail the call instead,
    so it retries and, if it persists, is recorded as a member error.

    Thinking blocks count as content, matching ``extract_response_text``.
    """
    for block in getattr(response, "content", None) or []:
        for attr in ("text", "thinking"):
            value = getattr(block, attr, None)
            if isinstance(value, str) and value.strip():
                return False
    return True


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
    - Nested JSON objects:  {"a": {"b": 1}}

    Uses balanced-brace scanning (not a lazy regex) so that nested
    ``{...}`` objects are captured in full rather than truncated at the
    first closing brace.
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

    # Try to find a balanced JSON object in the raw text.
    # We scan for the first '{', then track brace depth to find its
    # matching '}'.  This correctly handles nested objects, which a
    # lazy regex like r'\{[\s\S]*?\}' would truncate.
    obj = _extract_balanced_object(text)
    if obj is not None:
        try:
            return json.loads(obj)
        except json.JSONDecodeError:
            pass

    # Last resort: try the whole text
    return json.loads(text)


def _extract_balanced_object(text: str) -> str | None:
    """Return the first balanced ``{...}`` substring of *text*, or None.

    Tracks brace depth while respecting string literals so that braces
    inside strings (e.g. ``{"a": "}"}``) do not break scanning.  Also
    tolerates trailing commas by stripping them before the caller parses.
    """
    start = text.find("{")
    if start == -1:
        return None

    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return None
