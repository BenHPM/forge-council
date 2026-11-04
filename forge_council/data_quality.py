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
    "POSITION_LIMIT",
    "REASONING_LIMIT",
    "derive_experience_text",
    "derive_legacy_experience_text",
    "experience_topic",
    "looks_like_heading_position",
    "looks_like_planning",
    "looks_like_test_topic",
    "looks_like_thinking",
    "classify_verdict",
    "repair_bare_label_experience",
]

# How much of a stance/reasoning to keep.  200/300 cut many recent multi-clause
# verdicts mid-sentence (2026-11-04 audit: 54/121 positions ended exactly at 200),
# which is what L2 then judges.  These are storage caps, not prompt budgets —
# L3 already windows what it sends to the model.
POSITION_LIMIT = 400
REASONING_LIMIT = 600

# Planning/meta preambles models write before the actual position.
PLANNING_PREAMBLE_RE = re.compile(
    r"^(?:the user (?:wants|asked|is asking)|let me|i(?:'ll| will| need to| should)|"
    r"we need|okay|alright|hmm)\b",
    re.IGNORECASE,
)

# Deliberation that leaks out of a thinking block.  Kept narrow on purpose:
# "I am not moving off my position" is a stance, not planning.
THINKING_PREFIX_RE = re.compile(
    r"^(?:then\b|now\b|next\b|okay\b|alright\b|hmm\b|i'll\b|i will\b|i should\b|"
    r"i need to\b|we need\b|let me\b|the user\b)",
    re.IGNORECASE,
)

# A markdown heading is a section label unless it is a verdict label with
# content on the same line ("## Verdict: reject", "## 结论：建议拆分").
HEADING_RE = re.compile(r"^#{1,6}\s*(.*)$")
HEADING_NUMBER_RE = re.compile(r"^\d+[.)、]?\s*")
HEADING_STANCE_RE = re.compile(
    r"^(?:verdict|position|decision|recommendation|conclusion|结论|判定|立场|判断|观点|建议)"
    r"\s*(?:[:：]|[-—–])\s*\S",
    re.IGNORECASE,
)

# Words that make a non-heading line a stance ("Approve with conditions", "不支持").
VERDICT_WORD_RE = re.compile(
    r"(?:\b(?:approve|approv|reject|accept|block|conditional|support|oppose|"
    r"endorse|recommend|agree|disagree)\w*"
    r"|通过|拒绝|反对|支持|同意|不同意|驳回|批准|否决|建议|结论|成立|不成立|"
    r"可行|不可行|接受|不可接受)",
    re.IGNORECASE,
)

_SENTENCE_END_RE = re.compile(r"[。！？!?]|\.(?:\s|$)")

# Test/smoke topics are not growth data (docs/data-hygiene.md R2).  English
# matches need word boundaries so "testability"/"Strongest" don't trip it.
TEST_TOPIC_RE = re.compile(
    r"\b(?:tests?|smoke\w*|marker-check|save test|test topic|pytest)\b|测试|冒烟",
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


def looks_like_thinking(text: str) -> bool:
    """True when *text* looks like leaked deliberation rather than a stance."""
    return bool(THINKING_PREFIX_RE.match((text or "").strip()))


def looks_like_heading_position(position: str) -> bool:
    """True when the stored position is a markdown heading, not a stance."""
    return bool(HEADING_RE.match((position or "").strip()))


def looks_like_test_topic(topic: str) -> bool:
    """True for smoke/test topics that must not become growth data (R2).

    Anchored at the start and length-gated: a real discussion topic often quotes
    "tests"/"测试" in its injected context ("...152 条测试..."), while a test
    session starts with the marker ("smoke test:", "marker-check", "测试话题").
    """
    text = (topic or "").strip()
    return len(text) <= 200 and bool(TEST_TOPIC_RE.match(text))


def experience_topic(topic: str, limit: int = 200) -> str:
    """The discussion's own topic, without the caller-injected context block.

    L1 used ``session.topic[:100]``, which both cut real topics mid-sentence and
    kept the "## 上下文（由调用方注入）" block that can contain unrelated words
    (e.g. "tests") — enough to confuse test-topic detection and L2 context.
    """
    text = (topic or "").strip()
    head = re.split(r"\n#{1,6}\s*(?:上下文|Context)", text, maxsplit=1)[0].strip()
    return (head or text)[:limit]


def classify_verdict(response: str) -> str:
    """Classify a member response as ``reject`` / ``partial`` / ``""``.

    Used by blind-spot detection.  The old keyword scan fired on any
    "reject"/"do not" anywhere in the response, so "I do not accept the
    framing" and "Blocking on one point only" were reported as the synthesis
    overriding a rejection (12+ cross-project false positives).  A verdict is
    only a rejection when the *stance line* is an explicit reject, with no
    partial/conditional qualifier in front of it.
    """
    position, _ = derive_experience_text(response)
    line = (position or "").strip().lower()
    if not line:
        return ""
    partial_markers = (
        "blocking on one point", "non-blocking", "non blocking", "approve with",
        "conditional", "accept with", "with conditions", "partially",
        "有条件", "部分", "附条件", "非阻断",
    )
    if any(marker in line for marker in partial_markers):
        return "partial"
    reject_markers = (
        "reject", "block", "oppose", "not acceptable", "do not proceed",
        "拒绝", "否决", "驳回", "反对", "不可接受", "不同意",
    )
    if any(marker in line for marker in reject_markers):
        return "reject"
    return ""


def _clean_lines(response: str) -> list[str]:
    """Split into non-empty content lines, dropping fences and cut markers."""
    lines: list[str] = []
    for raw in response.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line or line.startswith("```") or line.startswith(_TRUNCATION_MARKER):
            continue
        lines.append(line)
    return lines


def _normalize_line(line: str) -> str:
    """Strip markdown heading/bold wrappers so stored text reads as prose."""
    text = (line or "").strip()
    heading = HEADING_RE.match(text)
    if heading:
        text = heading.group(1).strip()
        text = HEADING_NUMBER_RE.sub("", text).strip()
    for marker in ("**", "__", "*", "_", "`"):
        if len(text) > 2 * len(marker) and text.startswith(marker) and text.endswith(marker):
            text = text[len(marker):-len(marker)].strip()
    return " ".join(text.split())


def _is_heading(line: str) -> bool:
    return bool(HEADING_RE.match((line or "").strip()))


def _heading_is_stance(line: str) -> bool:
    """A heading stands on its own only when it carries verdict content.

    "## Verdict: reject" is a stance; "## Scope Guard", "## Operational Risks",
    "## 1. Substantive Position（…）" and "## Core Decision Question" are
    section labels — the stance is on a following line.
    """
    body = _normalize_line(line)
    if not body:
        return False
    if not HEADING_STANCE_RE.match(body):
        return False
    content = HEADING_STANCE_RE.sub("", body).strip(" （()）")
    return bool(content) and not TEMPLATE_LINE_RE.match(content)


def _is_stance_line(line: str) -> bool:
    """True when *line* can stand alone as the expert's position."""
    raw = (line or "").strip()
    if not raw or raw.startswith("```") or raw.startswith(_TRUNCATION_MARKER):
        return False
    if TEMPLATE_LINE_RE.match(raw) or PLANNING_PREAMBLE_RE.match(raw):
        return False
    if THINKING_PREFIX_RE.match(raw):
        return False
    if _is_heading(raw):
        return _heading_is_stance(raw)
    if BARE_LABEL_RE.match(raw):
        return False
    text = _normalize_line(raw)
    if VERDICT_WORD_RE.search(text):
        return True
    # A full sentence is usable even without an explicit verdict word; a short
    # fragment ("Item 2", "Risk: high") is an outline, not a stance.
    return len(text) >= 60 or bool(_SENTENCE_END_RE.search(text))


def _clip(text: str, limit: int) -> str:
    """Clip to *limit*, preferring a sentence boundary when one is available."""
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    window = text[:limit]
    boundary = max(
        window.rfind("。"), window.rfind("！"), window.rfind("？"),
        window.rfind("; "), window.rfind("；"), window.rfind(". "),
    )
    if boundary >= limit // 2:
        return window[: boundary + 1].strip()
    return window.rstrip()


def _position_and_reasoning(lines: list[str]) -> tuple[str, str]:
    """Pick the first real stance and the reasoning that follows it.

    Headings are structural, not stances: 15/121 stored positions were section
    titles such as ``## Scope Guard`` / ``## 核心决策问题与范围界定`` because the
    old code only advanced past the bare label ``## Position``.  Verdict-bearing
    headings ("## Verdict: reject") are kept.
    """
    if not lines:
        return "", ""

    start = 0
    while start < len(lines) - 1 and not _is_stance_line(lines[start]):
        # Do not scan forever: an outline can be long, but the answer is at
        # most a few lines below its heading.
        if start >= 6:
            break
        start += 1

    # Prefer an explicit verdict within the first few candidate lines: a
    # section header may be followed by context before the actual call.
    for index in range(start, min(start + 4, len(lines))):
        candidate = lines[index]
        if _is_heading(candidate):
            continue
        if VERDICT_WORD_RE.search(_normalize_line(candidate)):
            start = index
            break

    lines = lines[start:]
    position = _clip(_normalize_line(lines[0]), POSITION_LIMIT)
    if len(lines) > 1:
        # Reasoning must not reintroduce deliberation that the stance line
        # skipped: "Then table. Then: Steelman first?" is still thinking even
        # when it sits below a real verdict.
        reasoning_lines = [
            _normalize_line(line)
            for line in lines[1:5]
            if not PLANNING_PREAMBLE_RE.match(line)
            and not THINKING_PREFIX_RE.match(line)
        ]
        reasoning = (
            _clip(" ".join(reasoning_lines), REASONING_LIMIT)
            if reasoning_lines else position
        )
    else:
        reasoning = position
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
