"""Detection and repair of low-quality L1 experience text.

The 2026-10-25 usage audit found 74 of 115 L1 experiences carried a planning
preamble ("The user wants…", "Let me draft…") as their ``position``, and 31 more
carried only the empty label ``"## Position"``.  Root cause: ``extract_response_text``
concatenated thinking blocks with the answer, and ``_record_experiences`` took
the first line verbatim.  The extraction fix keeps new rows clean; this module
holds the detector plus repair paths for rows recorded before the fix.
"""

from __future__ import annotations

import re

__all__ = [
    "derive_experience_text",
    "derive_legacy_experience_text",
    "looks_like_planning",
    "repair_bare_label_experience",
]

# Planning/meta preambles models write before the actual position.
PLANNING_PREAMBLE_RE = re.compile(
    r"^(?:the user (?:wants|asked|is asking)|let me|i(?:'ll| will| need to| should)|"
    r"we need|okay|alright|hmm)\b",
    re.IGNORECASE,
)

# Where an actual answer typically starts: a heading or bold line whose label is
# a judgement, or a labelled verdict/position line (English and Chinese).
# Deliberately narrower than "any heading": a planning outline also contains
# "## Critical Flaws", which is not where the answer begins.
ANSWER_START_RE = re.compile(
    r"^(?:"
    r"#{1,6}\s*(?:\*\*)?\s*"
    r"(?:verdict|position|decision|recommendation|conclusion|结论|判定|立场|判断|观点|建议)\b"
    r"|\*\*\s*(?:verdict|position|decision|recommendation|conclusion|结论|判定|立场|判断)"
    r"|(?:verdict|position|decision|recommendation|conclusion|结论|判定|立场|判断)\s*[:：]"
    r")",
    re.IGNORECASE,
)

# A line holding only a label ("## Position", "**Verdict:**").  The stance is on
# the next line; recording the label alone is useless to L2.
BARE_LABEL_RE = re.compile(
    r"^(?:#{1,6}\s*)?(?:\*\*)?\s*"
    r"(?:verdict|position|decision|recommendation|conclusion|summary|reasoning|"
    r"analysis|rationale|结论|判定|立场|判断|观点|建议|理由|分析)"
    r"\s*(?:\([^)]{0,40}\))?\s*(?:\*\*)?\s*[:：]?$",
    re.IGNORECASE,
)

# An unfilled output template: "[Reject / Flawed but salvageable / …]",
# "<one sentence>", "{{verdict}}".
TEMPLATE_LINE_RE = re.compile(r"^(?:\[[^\]]*\]|<[^>]*>|\{\{[^}]*\}\})$")

_TRUNCATION_MARKER = "[FORGE_COUNCIL: response truncated"


def looks_like_planning(text: str) -> bool:
    """True when *text* starts with a model's private planning narration."""
    return bool(PLANNING_PREAMBLE_RE.match((text or "").strip()))


def _clean_lines(response: str) -> list[str]:
    """Split into non-empty content lines, dropping fences and cut markers."""
    lines: list[str] = []
    for raw in response.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line or line.startswith("```") or line.startswith(_TRUNCATION_MARKER):
            continue
        lines.append(line)
    return lines


def _position_and_reasoning(lines: list[str]) -> tuple[str, str]:
    if not lines:
        return "", ""
    # "## Position" on its own line is a label, not a position — advance to the
    # line that actually states the stance.
    start = 0
    while start < len(lines) - 1 and BARE_LABEL_RE.match(lines[start]):
        start += 1
    lines = lines[start:]
    position = lines[0][:200]
    reasoning = " ".join(lines[1:5])[:300] if len(lines) > 1 else position[:200]
    return position, reasoning


def derive_experience_text(response: str) -> tuple[str, str]:
    """Split an answer-only response into ``(position, reasoning)``.

    Skips blank lines, markdown fences, the truncation marker, and leading
    planning preambles so L2 calibration and L3 evolution read an actual
    stance rather than the model's private outline.
    """
    cleaned = _clean_lines(response)
    # Drop leading deliberation lines, but never discard the only line.
    while len(cleaned) > 1 and PLANNING_PREAMBLE_RE.match(cleaned[0]):
        cleaned.pop(0)
    return _position_and_reasoning(cleaned)


def derive_legacy_experience_text(response: str) -> tuple[str, str]:
    """Repair a response that still contains the old thinking-block prefix.

    Rows recorded before the extraction fix store thinking + answer
    concatenated, so stripping only leading preamble lines is not enough: the
    thinking block can run for several lines and even sketch an answer outline.
    A real answer starts at a judgement marker whose next line is substantive;
    a marker followed by an unfilled template ("[Reject / … — one sentence]")
    belongs to the outline, so keep scanning.
    """
    cleaned = _clean_lines(response)
    for index, line in enumerate(cleaned):
        if not ANSWER_START_RE.match(line):
            continue
        # The marker line itself carries the stance ("Verdict: split it").
        if not BARE_LABEL_RE.match(line):
            return _position_and_reasoning(cleaned[index:])
        # A bare "## Position" is only usable when the next line is real text.
        if index + 1 >= len(cleaned):
            continue
        following = cleaned[index + 1]
        if (
            TEMPLATE_LINE_RE.match(following)
            or "one sentence" in following.lower()
            or BARE_LABEL_RE.match(following)
            or ANSWER_START_RE.match(following)
        ):
            continue
        return _position_and_reasoning(cleaned[index:])
    # No judgement marker: the thinking block and the answer cannot be told
    # apart post hoc, and guessing would record planning text as a stance.
    # Report it as unrepairable instead.
    return "", ""


def _first_sentence(text: str, limit: int = 200) -> str:
    """Return the first sentence of *text*, at most *limit* characters."""
    text = " ".join(text.split())
    if not text:
        return ""
    for index, char in enumerate(text):
        if index >= limit:
            return text[:limit].strip()
        if char in "。！？!?" or (
            char == "." and index + 1 < len(text) and text[index + 1].isspace()
        ):
            return text[: index + 1].strip()
    return text[:limit].strip()


def repair_bare_label_experience(
    position: str, reasoning: str
) -> tuple[str, str] | None:
    """Promote the stance out of ``reasoning`` when ``position`` is a label.

    Older sessions stored ``position="## Position"`` and put the actual verdict
    at the head of ``reasoning_summary``.  The calibration judge read both, so
    the outcome stays valid — only the stored position needs fixing.  Returns
    ``None`` when the row does not have this shape.
    """
    if not BARE_LABEL_RE.match((position or "").strip()):
        return None
    reasoning = " ".join((reasoning or "").split())
    if not reasoning:
        return None
    stance = _first_sentence(reasoning, 200)
    if not stance:
        return None
    remainder = reasoning[len(stance):].strip()
    return stance, (remainder[:300] if remainder else stance[:300])
