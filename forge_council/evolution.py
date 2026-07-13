"""Evolution — analyze calibration history to improve expert prompts (L3)."""

from __future__ import annotations

import json
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any

from anthropic import AsyncAnthropic

from forge_council.config import _normalize_api_key
from forge_council.engine import CouncilEngine
from forge_council.json_utils import extract_json, extract_response_text
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, Experience
from forge_council.roles import ROLE_PERSPECTIVES

logger = logging.getLogger(__name__)

__all__ = ["EvolutionReport", "EvolutionEngine", "EvolutionWriter"]

EVOLUTION_PROMPT = """You are analyzing calibration data for a council expert role to identify how their evaluation framework can improve.

## Role: {role}
## Current Perspective: {current_perspective}

## Calibration History ({total_calibrations} records)
{calibration_summary}

## Outcome Distribution
{outcome_distribution}

## Recent Calibration Notes
{recent_notes}

## Your Task
Analyze the calibration patterns and propose prompt improvements. Focus on:

1. **Blind spots** — What types of outcomes does this role consistently miss?
2. **Bias patterns** — Does the role over-weight certain factors? Under-weight others?
3. **Prompt adjustments** — What specific changes to the role's evaluation framework would improve accuracy?

Respond with ONLY a JSON object:
{{
  "blinders": ["list of identified blind spots"],
  "biases": ["list of bias patterns"],
  "suggested_perspective_additions": ["specific additions to the role's perspective"],
  "suggested_framework_changes": ["specific changes to the evaluation framework"],
  "confidence": "high|medium|low",
  "summary": "2-3 sentence analysis"
}}"""


class EvolutionReport:
    """Result of an evolution analysis for a role."""

    def __init__(self, role: AgentRole):
        self.role = role
        self.blinders: list[str] = []
        self.biases: list[str] = []
        self.suggested_perspective_additions: list[str] = []
        self.suggested_framework_changes: list[str] = []
        self.confidence: str = "medium"
        self.summary: str = ""
        self.raw: dict[str, Any] = {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role.value,
            "blinders": self.blinders,
            "biases": self.biases,
            "suggested_perspective_additions": self.suggested_perspective_additions,
            "suggested_framework_changes": self.suggested_framework_changes,
            "confidence": self.confidence,
            "summary": self.summary,
        }


class EvolutionEngine:
    """Analyzes calibration history to propose expert prompt improvements."""

    DEFAULT_MODEL = "claude-sonnet-4-6"

    def __init__(
        self,
        proxy_url: str = "http://127.0.0.1:15721",
        api_key: str | None = None,
        model: str | None = None,
        client: Any | None = None,
    ):
        self.model = model or self.DEFAULT_MODEL
        if client is not None:
            self.client = client
        else:
            self.api_key = _normalize_api_key(api_key)
            self.client = AsyncAnthropic(api_key=self.api_key, base_url=proxy_url)

    async def evolve_role(
        self,
        role: AgentRole,
        memory: RoleMemory,
        engine: CouncilEngine,
        min_calibrations: int = 5,
    ) -> EvolutionReport | None:
        """Analyze a role's calibration history and propose improvements.

        Args:
            role: The role to analyze.
            memory: RoleMemory instance with calibration data.
            engine: CouncilEngine instance (for accessing current prompts).
            min_calibrations: Minimum calibrated experiences needed for analysis.

        Returns:
            EvolutionReport with suggested improvements, or None if insufficient data.
        """
        experiences = memory.load_for_role(role, limit=50)
        calibrated = [e for e in experiences if e.outcome is not None]

        if len(calibrated) < min_calibrations:
            logger.info(
                "Role %s has %d calibrations (need %d for evolution)",
                role.value, len(calibrated), min_calibrations,
            )
            return None

        report = EvolutionReport(role)

        # Build analysis data
        outcome_dist = Counter(e.outcome for e in calibrated)
        outcome_str = "\n".join(f"  - {k}: {v}" for k, v in sorted(outcome_dist.items()))

        recent_notes = "\n".join(
            f"- [{e.topic[:40]}] {e.outcome}: {e.outcome_notes[:100]}"
            for e in calibrated[:10]
        )

        # Build calibration summary
        calibration_summary = "\n".join(
            f"- Topic: {e.topic[:50]} | Position: {e.position[:80]} | Outcome: {e.outcome}"
            for e in calibrated[:20]
        )

        current_perspective = ROLE_PERSPECTIVES.get(role, "")

        prompt = EVOLUTION_PROMPT.format(
            role=role.value,
            current_perspective=current_perspective[:500],
            total_calibrations=len(calibrated),
            calibration_summary=calibration_summary,
            outcome_distribution=outcome_str,
            recent_notes=recent_notes,
        )

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}],
            )
            text = extract_response_text(response)

            # Parse JSON response using robust extractor
            data = extract_json(text)
            report.blinders = data.get("blinders", [])
            report.biases = data.get("biases", [])
            report.suggested_perspective_additions = data.get("suggested_perspective_additions", [])
            report.suggested_framework_changes = data.get("suggested_framework_changes", [])
            report.confidence = data.get("confidence", "medium")
            report.summary = data.get("summary", "")
            report.raw = data

        except (json.JSONDecodeError, Exception) as exc:
            logger.warning("Evolution analysis failed for %s: %s", role.value, exc)
            report.summary = f"Analysis failed: {exc}"

        return report


class EvolutionWriter:
    """Writes evolution report suggestions back into forge_council/roles.py.

    For direct API use, pass a custom ``roles_file`` path to target a
    different roles definition file.
    """

    DEFAULT_ROLES_FILE = (
        Path(__file__).resolve().parent.parent / "forge_council" / "roles.py"
    )

    def __init__(self, roles_file: str | Path | None = None):
        self.roles_file = Path(roles_file) if roles_file else self.DEFAULT_ROLES_FILE

    def apply(self, report: EvolutionReport, dry_run: bool = False) -> dict[str, Any]:
        """Apply suggested improvements from an EvolutionReport to roles.py.

        - ``suggested_perspective_additions`` are appended as new quoted sentences
          to the corresponding entry in ``ROLE_PERSPECTIVES``.
        - ``suggested_framework_changes`` are inserted before the closing
          triple-quote of the role's ``ROLE_PROMPTS`` template body.

        Args:
            report: EvolutionReport with the suggestions.
            dry_run: When True, return a description without modifying the file.

        Returns:
            A summary dict with ``applied`` count and ``skipped`` list.
        """
        if not self.roles_file.exists():
            raise FileNotFoundError(f"roles file not found at {self.roles_file}")

        source = self.roles_file.read_text(encoding="utf-8")
        additions = report.suggested_perspective_additions or []
        changes = report.suggested_framework_changes or []

        new_source = source
        applied: list[str] = []
        skipped: list[str] = []

        # ── 1. Apply perspective additions ─────────────────────────────────────
        if additions:
            new_source, applied_a, skipped_a = self._apply_perspective_additions(
                new_source, additions, report.role, role_member_name="ROLE_PERSPECTIVES"
            )
            applied.extend(applied_a)
            skipped.extend(skipped_a)

        # ── 2. Apply framework changes ─────────────────────────────────────────
        if changes:
            new_source, applied_c, skipped_c = self._apply_framework_changes(
                new_source, changes, report.role, role_member_name="ROLE_PROMPTS"
            )
            applied.extend(applied_c)
            skipped.extend(skipped_c)

        if dry_run:
            return {"dry_run": True, "would_apply": applied, "skipped": skipped}

        self.roles_file.write_text(new_source, encoding="utf-8")
        return {"applied": applied, "skipped": skipped}

    # ── internal helpers ───────────────────────────────────────────────────

    @staticmethod
    def _find_dict_entry_in_section(
        source: str, section_name: str, key: str,
    ) -> tuple[int, int] | None:
        """Find a dict entry ``key: <value>`` inside the named dict assignment.

        Scans from the ``section_name = {`` declaration to the closing ``}``
        of that dict, then locates ``key: `` and uses balanced-parenthesis
        scanning to find the value.

        Args:
            source: Full source text.
            section_name: Variable name like ``ROLE_PERSPECTIVES`` or ``ROLE_PROMPTS``.
            key: Dict key string like ``AgentRole.ARCHITECT``.

        Returns:
            (value_start, value_end) where the slice source[start:end] is the
            full value expression (including parentheses for multi-line strings),
            or None if not found.
        """
        section_marker = section_name + ":"
        section_start = source.find(section_marker)
        if section_start == -1:
            return None

        # Find the dict opening `= {` after the annotation
        eq_start = source.find("= {", section_start)
        if eq_start == -1:
            return None

        # Find the matching } for this dict
        dict_start = eq_start + 3  # past `= {` (the `{` is already counted)
        depth = 1
        i = dict_start
        while depth > 0 and i < len(source):
            if source[i] == "{":
                depth += 1
            elif source[i] == "}":
                depth -= 1
            i += 1
        section_end = i  # points right after the closing }

        # Constrain the key search to within the section
        section_fragment = source[section_start:section_end]

        # Find the key within the section
        marker = key + ": "
        idx = section_fragment.find(marker)
        if idx == -1:
            return None

        value_start = section_start + idx + len(marker)

        if source[value_start] == "(":
            depth = 1
            j = value_start + 1
            while depth > 0 and j < len(source):
                if source[j] == "(":
                    depth += 1
                elif source[j] == ")":
                    depth -= 1
                j += 1
            value_end = j
        elif source[value_start] == '"':
            # Triple-quoted string — find closing """, staying within the section
            j = source.find('"""', value_start + 1)
            value_end = j + 3
        else:
            j = value_start
            while j < len(source) and source[j] not in (",", "}", "\n"):
                j += 1
            value_end = j

        return value_start, value_end

    def _apply_perspective_additions(
        self, source: str, additions: list[str], role: AgentRole, role_member_name: str,
    ) -> tuple[str, list[str], list[str]]:
        """Append perspective additions to a ROLE_PERSPECTIVES entry."""
        key = f"AgentRole.{role.name}"
        span = self._find_dict_entry_in_section(source, role_member_name, key)
        if span is None:
            logger.warning("Could not locate %s perspective in roles.py", key)
            return source, [], list(additions)

        value_start, value_end = span
        current_value = source[value_start:value_end]

        # Collect existing content for dedup
        existing: set[str] = set()
        for line in current_value.splitlines():
            stripped = line.strip()
            # Extract all quoted strings from the line
            for m in re.finditer(r'"([^"]*)"', stripped):
                val = m.group(1).strip()
                if val:
                    existing.add(val)
            # Also check single-quoted strings
            for m in re.finditer(r"'([^']*)'", stripped):
                val = m.group(1).strip()
                if val:
                    existing.add(val)

        indent = "        "
        new_lines: list[str] = []
        applied: list[str] = []
        skipped: list[str] = []

        for addition in additions:
            normalized = addition.strip().rstrip('". ').rstrip("'. ")
            if not normalized:
                continue
            # Also check if any existing entry contains this addition
            already_present = normalized in existing or any(
                normalized in e for e in existing
            )
            if already_present:
                skipped.append(addition)
            else:
                escaped = addition.replace('"', '\\"')
                text = escaped.rstrip('"').rstrip()
                if not text.endswith('.'):
                    text += '.'
                new_lines.append(f'{indent}"{text} "')
                existing.add(normalized)
                applied.append(addition)

        if not new_lines:
            return source, applied, skipped

        # Insert before the closing `)` of the value.
        ins = value_end - 1  # position of closing `)`
        # Ensure the insertion starts on a new line for clean formatting
        if source[ins - 1] != '\n':
            insertion = "\n" + "\n".join(new_lines)
        else:
            insertion = "\n".join(new_lines)
        new_source = source[:ins] + insertion + source[ins:]
        return new_source, applied, skipped

    def _apply_framework_changes(
        self, source: str, changes: list[str], role: AgentRole, role_member_name: str,
    ) -> tuple[str, list[str], list[str]]:
        """Append framework changes to a ROLE_PROMPTS entry for the role."""
        key = f"AgentRole.{role.name}"
        span = self._find_dict_entry_in_section(source, role_member_name, key)
        if span is None:
            logger.warning("Could not locate %s prompt in roles.py", key)
            return source, [], list(changes)

        value_start, value_end = span
        prompt_body = source[value_start:value_end]

        indent = "    "
        new_items: list[str] = []
        applied: list[str] = []
        skipped: list[str] = []

        for change in changes:
            if change not in prompt_body:
                new_items.append(f"\n{indent}{change}")
                applied.append(change)
            else:
                skipped.append(change)

        if not new_items:
            return source, applied, skipped

        # For triple-quoted strings, insert before the closing """.
        # value_end points just past the closing `"""`.
        # For parenthesized multi-line strings, insert before the closing `)`.
        if source[value_start] == '"':
            # Walk back from the closing """ to find the last newline
            # in the prompt body, then insert after it (so the """ stays
            # properly at the end of the string).
            close_pos = value_end - 3  # first `"` of closing `"""`
            ins = close_pos
            # Walk back past any content lines to the last newline
            while ins > value_start and source[ins] != '\n':
                ins -= 1
            ins += 1  # position right after the last newline before """
        else:
            # Parenthesized: insert new lines before the closing `)`.
            # Walk back from the `)` past any whitespace on that line to
            # find the preceding newline, then insert right after it.
            ins = value_end - 1  # position of closing `)`
            pos = ins - 1
            while pos > value_start and source[pos] in (' ', '\t'):
                pos -= 1
            ins = pos + 1  # first char after the preceding newline

        insertion = "".join(new_items)
        new_source = source[:ins] + insertion + source[ins:]
        return new_source, applied, skipped

    def revert(self) -> dict[str, Any]:
        """Revert roles.py to the last committed version (git checkout).

        Returns:
            Dict with ``reverted`` boolean.
        """
        import subprocess

        result = subprocess.run(
            ["git", "checkout", "--", str(self.roles_file)],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return {"reverted": True}
        return {
            "reverted": False,
            "error": result.stderr or result.stdout,
        }
