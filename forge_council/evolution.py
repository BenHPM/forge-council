"""Evolution — analyze calibration history to improve expert prompts (L3)."""

from __future__ import annotations

import json
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from forge_council.config import _normalize_api_key, build_async_client, get_output_budgets
from forge_council.engine import CouncilEngine
from forge_council.json_utils import extract_json, extract_response_text
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, Experience, ModelTier
from forge_council.model_allocation import resolve_model_id
from forge_council.roles import ROLE_PERSPECTIVES, ROLE_PROMPTS

logger = logging.getLogger(__name__)

__all__ = ["EvolutionReport", "EvolutionEngine", "EvolutionWriter"]

# L3 is append-only by design (an evolution must never silently delete guidance),
# but unbounded appending produced six perspectives of 1.6k-2.8k chars with the
# same instructions repeated 2-3 times.  Past this budget the writer consolidates
# instead of appending: rewrite to the budget, preserve every distinct
# instruction, drop duplicates.
MAX_PERSPECTIVE_CHARS = 2000
# ROLE_PROMPTS carries the evaluation framework (output format + appended rules).
# It grew 2-4x its baseline because the evolution prompt never showed the model
# the existing framework, so every run re-added overlapping rules.  Keep a
# bounded framework too, and consolidate instead of appending past this.
MAX_PROMPT_CHARS = 3000
# Near-duplicate threshold for sentence-level Jaccard similarity.  Paraphrases
# ("always evaluate feedback loops" / "define the feedback loop explicitly")
# score well above this; genuinely new guidance scores well below it.
_DUPLICATE_SIMILARITY = 0.7


_STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "for", "to", "of", "in", "on", "at",
    "by", "with", "from", "as", "is", "are", "be", "it", "its", "this", "that",
    "these", "those", "if", "then", "when", "what", "which", "where", "how",
    "not", "no", "do", "does", "did", "can", "should", "must", "may", "will",
    "would", "could", "every", "each", "all", "any", "some", "more", "most",
    "other", "than", "so", "such", "also", "only", "into", "over", "under",
    "about", "after", "before", "between", "per", "via", "use", "using",
}


def _token_set(text: str) -> set[str]:
    """Content tokens for near-duplicate detection (English words + CJK bigrams)."""
    text = (text or "").lower()
    words = {
        word for word in re.findall(r"[a-z0-9_]+", text)
        if len(word) >= 3 and word not in _STOPWORDS
    }
    cjk = re.findall(r"[一-鿿]", text)
    bigrams = {"".join(pair) for pair in zip(cjk, cjk[1:])}
    return words | bigrams


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _dedupe_text(text: str, joiner: str = " ") -> str:
    """Drop near-duplicate sentences without calling a model.

    Deterministic fallback for consolidation: append-only evolution repeats the
    same rule in paraphrase form, and an LLM rewrite is not guaranteed to be
    shorter.  This keeps the first occurrence of each unit and preserves the
    ``{perspective}`` placeholder.
    """
    units = [u.strip() for u in re.split(r"(?<=[.!?。！？])\s+|\n+", text or "") if u.strip()]
    kept: list[str] = []
    kept_tokens: list[set[str]] = []
    for unit in units:
        tokens = _token_set(unit)
        if "{perspective}" not in unit and tokens and any(
            _jaccard(tokens, other) >= _DUPLICATE_SIMILARITY for other in kept_tokens
        ):
            continue
        kept.append(unit)
        if tokens:
            kept_tokens.append(tokens)
    return joiner.join(kept)


def _packaged_value(role: AgentRole, section: str) -> str:
    """The package baseline for a role section (roles_data.yaml)."""
    try:
        raw = yaml.safe_load(
            (Path(__file__).resolve().parent / "roles_data.yaml").read_text(encoding="utf-8")
        )
        return ((raw or {}).get(section, {}) or {}).get(role.value, "")
    except Exception:
        return ""


def _bounded_text(
    text: str, limit: int, joiner: str = " ", marker: str | None = None,
) -> str:
    """Dedupe, then fit *text* into *limit* chars deterministically.

    The upstream model asked to "rewrite shorter" returned 17k-29k-char
    analyses on cc-switch, so consolidation cannot depend on it.  This is the
    guaranteed bound: keep the first occurrence of each instruction, then keep
    a head slice (core role definition / output format) and a tail slice (the
    newest evolved guidance), dropping the middle with an explicit note.
    ``marker`` (the ``{perspective}`` placeholder) is always re-appended last.
    """
    marker = marker or ""
    budget = max(1, limit - (len(marker) + 2 if marker else 0))
    deduped = _dedupe_text(text, joiner)
    if len(deduped) + (len(marker) + 2 if marker else 0) <= limit:
        if marker:
            units = [u for u in re.split(r"\n+", deduped) if marker not in u]
            return "\n".join(units).rstrip() + "\n\n" + marker
        return deduped

    units = [u.strip() for u in re.split(r"(?<=[.!?。！？])\s+|\n+", deduped) if u.strip()]
    if marker:
        units = [u for u in units if marker not in u]
    note_len = 64
    head_budget = int((budget - note_len) * 0.4)
    tail_budget = (budget - note_len) - head_budget

    head: list[str] = []
    used = 0
    for unit in units:
        if used + len(unit) + 1 > head_budget:
            break
        head.append(unit)
        used += len(unit) + 1

    tail: list[str] = []
    used = 0
    for unit in reversed(units[len(head):]):
        if used + len(unit) + 1 > tail_budget:
            break
        tail.append(unit)
        used += len(unit) + 1
    tail.reverse()

    omitted = len(units) - len(head) - len(tail)
    note = (
        f"[... {omitted} rules omitted to stay within {limit} chars ...]"
        if omitted > 0 else ""
    )
    parts = head + ([note] if note else []) + tail
    body = joiner.join(parts).strip()
    if marker:
        body = body.rstrip() + "\n\n" + marker
    return body[:limit]


EVOLUTION_PROMPT = """You are analyzing calibration data for a council expert role to identify how their evaluation framework can improve.

## Role: {role}
## Current Perspective: {current_perspective}

## Current Evaluation Framework (output format + rules already in force)
{current_framework}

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

The current perspective and evaluation framework are shown in full. Do NOT
repeat guidance either already contains — including paraphrases. An addition
must say something materially new.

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

    def __init__(
        self,
        proxy_url: str = "http://127.0.0.1:15721",
        api_key: str | None = None,
        model: str | None = None,
        client: Any | None = None,
    ):
        # Tier-alias convention (docs/model-call-conventions.md): resolve via
        # resolve_model_id so alias mode sends bare tier names to cc-switch.
        self.model = model or resolve_model_id(ModelTier.SONNET)
        if client is not None:
            self.client = client
        else:
            self.api_key = _normalize_api_key(api_key)
            self.client = build_async_client(proxy_url, self.api_key)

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
        current_framework = ROLE_PROMPTS.get(role, "")

        prompt = EVOLUTION_PROMPT.format(
            role=role.value,
            # Full perspective + framework, not a 500-char head: the old
            # truncation hid the last 2k chars from the model that was proposing
            # additions, so it could not see (and therefore repeated) what was
            # already there.
            current_perspective=current_perspective,
            current_framework=current_framework,
            total_calibrations=len(calibrated),
            calibration_summary=calibration_summary,
            outcome_distribution=outcome_str,
            recent_notes=recent_notes,
        )

        text = ""
        try:
            response = await self.client.messages.create(
                model=self.model,
                # Same failure class as the calibration P0: sonnet (via the
                # cc-switch proxy) emits a long thinking block that can eat the
                # whole budget at small max_tokens, so the JSON text block is
                # never produced and extract_json fails with "Expecting value
                # at char 0". max_tokens is only a ceiling (billing is actual
                # usage), so give thinking room it cannot starve the output.
                # Do NOT send thinking={"type": "disabled"} — strict
                # Anthropic-compat upstreams reject it with a 400.
                max_tokens=get_output_budgets()["json"],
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

        except Exception as exc:
            logger.warning("Evolution analysis failed for %s: %s%s", role.value, exc,
                f" | raw output preview: {text[:200]!r}" if text else "")
            # Keep raw output for diagnosis instead of silently collapsing —
            # a silent collapse here is what made L3 look perpetually dead.
            report.summary = f"EVOLUTION_ERROR: {exc}"
            preview = text[:500] + ("..." if len(text) > 500 else "")
            if preview:
                report.summary += f"\n--- raw output ---\n{preview}"

        return report

    async def consolidate_perspective(
        self,
        role: AgentRole,
        perspective: str,
        limit: int = MAX_PERSPECTIVE_CHARS,
    ) -> str:
        """Bound an over-budget perspective deterministically.

        The model is not in this path: cc-switch returned 17k-29k-char
        "rewrites" for a 4k perspective.  Dedupe near-duplicate instructions,
        then keep a head/tail slice within the budget.
        """
        if len(perspective) <= limit:
            return perspective

        # Keep the packaged perspective verbatim (including its trailing
        # whitespace): growth_sync decomposes the published baseline as
        # "packaged + appended text", and a rewritten prefix breaks that merge.
        base = _packaged_value(role, "ROLE_PERSPECTIVES")
        if base and perspective.startswith(base):
            extras = perspective[len(base):].strip()
            bounded_extras = _bounded_text(extras, max(1, limit - len(base)), " ") if extras else ""
            final = base + bounded_extras
            if len(final) <= limit and len(final) < len(perspective):
                return final

        bounded = _bounded_text(perspective, limit, " ")
        if len(bounded) >= len(perspective):
            logger.warning(
                "Consolidation for %s could not shrink %d chars; keeping original",
                role.value, len(perspective),
            )
            return perspective
        return bounded

    async def consolidate_prompt(
        self,
        role: AgentRole,
        prompt: str,
        limit: int = MAX_PROMPT_CHARS,
    ) -> str:
        """Bound an over-budget framework, preserving {perspective} exactly once."""
        if len(prompt) <= limit:
            return prompt
        marker = "{perspective}"
        if prompt.count(marker) != 1:
            logger.warning(
                "Prompt consolidation for %s: expected exactly one {perspective} "
                "placeholder, found %d; keeping original",
                role.value, prompt.count(marker),
            )
            return prompt

        # Preserve the base prompt head and tail verbatim; only the appended
        # framework rules may be trimmed.  growth_sync decomposes the baseline
        # as base_head + appended + marker + base_tail; a rewritten head breaks
        # that merge and turns every pull into a conflict.
        baseline_prompt = _packaged_value(role, "ROLE_PROMPTS")
        base_head, _, base_tail = baseline_prompt.partition(marker)
        if base_head and prompt.startswith(base_head):
            extras = prompt[len(base_head):]
            if base_tail and extras.endswith(base_tail):
                extras = extras[: -len(base_tail)]
            extras = extras.replace(marker, "").strip()
            separator = "" if base_head.endswith((" ", "\n")) else "\n\n"
            extra_budget = max(
                1, limit - len(base_head) - len(base_tail) - len(marker) - len(separator)
            )
            bounded_extras = _bounded_text(extras, extra_budget, "\n") if extras else ""
            final = (
                base_head
                + (separator + bounded_extras if bounded_extras else "")
                + marker
                + base_tail
            )
            if len(final) <= limit and len(final) < len(prompt):
                return final

        bounded = _bounded_text(prompt, limit, "\n", marker=marker)
        if len(bounded) >= len(prompt):
            logger.warning(
                "Prompt consolidation for %s could not shrink %d chars; keeping original",
                role.value, len(prompt),
            )
            return prompt
        return bounded


class EvolutionWriter:
    """Writes evolution report suggestions into per-project role overrides.

    Evolution writes to ``~/.forge-council/projects/<name>/role_overrides.yaml``
    so that each project's role evolution is isolated.  The loader
    (``roles.py``) merges: built-in defaults → package roles_data.yaml →
    project-specific overrides.

    For direct API use, pass a custom ``data_file`` path to target a
    different YAML data file.
    """

    DEFAULT_DATA_FILE = (
        Path(__file__).resolve().parent / "roles_data.yaml"
    )

    def __init__(self, data_file: str | Path | None = None, *, roles_file: str | Path | None = None,
                 project_name: str | None = None):
        """Initialize EvolutionWriter.

        Args:
            data_file: Path to the YAML data file. When ``None`` and
                ``project_name`` is provided, writes to the project's
                override file at
                ``~/.forge-council/projects/<name>/role_overrides.yaml``.
                When both are ``None``, falls back to the package's
                ``roles_data.yaml`` (legacy behavior).
            roles_file: Legacy parameter — accepted for backward compatibility
                but ignored.
            project_name: Project name for per-project override path.
        """
        if roles_file is not None and data_file is None:
            # Backward compat: if caller passed roles_file, use the
            # corresponding roles_data.yaml in the same directory.
            self.data_file = Path(roles_file).parent / "roles_data.yaml"
        elif data_file is not None:
            self.data_file = Path(data_file)
        elif project_name is not None:
            # Per-project override path
            from forge_council.data_dir import resolve_data_dir
            project_dir = resolve_data_dir(project_name=project_name)
            self.data_file = project_dir / "role_overrides.yaml"
        else:
            self.data_file = self.DEFAULT_DATA_FILE

        # Keep roles_file as a property for backward-compatible test access.
        self._roles_file = self.data_file

    @property
    def roles_file(self) -> Path:
        """Legacy property — returns the data file path for backward compat."""
        return self._roles_file

    def apply(self, report: EvolutionReport, dry_run: bool = False) -> dict[str, Any]:
        """Apply suggested improvements from an EvolutionReport to roles_data.yaml.

        - ``suggested_perspective_additions`` are appended as new sentences
          to the corresponding entry in ``ROLE_PERSPECTIVES``.
        - ``suggested_framework_changes`` are inserted before the
          ``{perspective}`` placeholder in the role's ``ROLE_PROMPTS`` template.

        Args:
            report: EvolutionReport with the suggestions.
            dry_run: When True, return a description without modifying the file.

        Returns:
            A summary dict with ``applied`` count and ``skipped`` list.
        """
        additions = report.suggested_perspective_additions or []
        changes = report.suggested_framework_changes or []

        if not additions and not changes:
            return {"applied": [], "skipped": []}

        # Load current YAML data (or start fresh if file missing)
        data = self._load_yaml()

        applied: list[str] = []
        skipped: list[str] = []

        role_key = report.role.value  # e.g. "SystemArchitect"

        # The override file only ever holds evolved entries, so a role may have
        # no baseline prompt/perspective there yet. Evolutions are edits to the
        # FULL template (framework changes are inserted before the
        # ``{perspective}`` placeholder), so seed the entry from the package
        # roles_data.yaml before applying — otherwise a fresh override file
        # would end up storing a prompt with no template/placeholder and clobber
        # the real template at load time.
        baseline = self._load_baseline()
        data.setdefault("ROLE_PROMPTS", {}).setdefault(role_key, baseline["ROLE_PROMPTS"].get(role_key, ""))
        data.setdefault("ROLE_PERSPECTIVES", {}).setdefault(role_key, baseline["ROLE_PERSPECTIVES"].get(role_key, ""))

        # ── 1. Apply perspective additions ─────────────────────────────────────
        if additions:
            applied_a, skipped_a = self._apply_perspective_additions(
                data, role_key, additions,
            )
            applied.extend(applied_a)
            skipped.extend(skipped_a)

        # ── 2. Apply framework changes ─────────────────────────────────────────
        if changes:
            applied_c, skipped_c = self._apply_framework_changes(
                data, role_key, changes,
            )
            applied.extend(applied_c)
            skipped.extend(skipped_c)

        if dry_run:
            return {"dry_run": True, "would_apply": applied, "skipped": skipped}

        self._save_yaml(data)
        return {"applied": applied, "skipped": skipped}

    # ── internal helpers ───────────────────────────────────────────────────

    def set_perspective(self, role: AgentRole, perspective: str) -> None:
        """Replace a role's perspective wholesale (bounded consolidation)."""
        data = self._load_yaml()
        baseline = self._load_baseline()
        data.setdefault("ROLE_PROMPTS", {}).setdefault(
            role.value, baseline["ROLE_PROMPTS"].get(role.value, "")
        )
        data.setdefault("ROLE_PERSPECTIVES", {})[role.value] = perspective
        self._save_yaml(data)

    def get_perspective(self, role: AgentRole) -> str:
        """Read the role's effective perspective from this override file."""
        return self._load_yaml().get("ROLE_PERSPECTIVES", {}).get(role.value, "")

    def set_prompt(self, role: AgentRole, prompt: str) -> None:
        """Replace a role's evaluation framework wholesale (bounded consolidation)."""
        data = self._load_yaml()
        baseline = self._load_baseline()
        data.setdefault("ROLE_PERSPECTIVES", {}).setdefault(
            role.value, baseline["ROLE_PERSPECTIVES"].get(role.value, "")
        )
        data.setdefault("ROLE_PROMPTS", {})[role.value] = prompt
        self._save_yaml(data)

    def get_prompt(self, role: AgentRole) -> str:
        """Read the role's effective framework from this override file."""
        return self._load_yaml().get("ROLE_PROMPTS", {}).get(role.value, "")

    def _load_yaml(self) -> dict[str, Any]:
        """Load the YAML data file, returning a structured dict."""
        if not self.data_file.exists():
            return {"ROLE_PERSPECTIVES": {}, "ROLE_PROMPTS": {}}

        try:
            raw = yaml.safe_load(self.data_file.read_text(encoding="utf-8"))
        except Exception:
            logger.warning("Failed to load %s — starting fresh", self.data_file, exc_info=True)
            return {"ROLE_PERSPECTIVES": {}, "ROLE_PROMPTS": {}}

        if not isinstance(raw, dict):
            return {"ROLE_PERSPECTIVES": {}, "ROLE_PROMPTS": {}}

        # Ensure both top-level keys exist
        raw.setdefault("ROLE_PERSPECTIVES", {})
        raw.setdefault("ROLE_PROMPTS", {})
        return raw

    def _load_baseline(self) -> dict[str, dict[str, str]]:
        """Load the package roles_data.yaml as the evolution baseline.

        The override file only stores evolved entries, so roles that were never
        evolved have no template there.  Applying framework changes to an empty
        string would write back a prompt with no ``{perspective}`` placeholder,
        clobbering the real template.  Seed from the package file instead.
        """
        prompts: dict[str, str] = {}
        perspectives: dict[str, str] = {}
        baseline_file = self.DEFAULT_DATA_FILE
        if baseline_file.exists():
            try:
                raw = yaml.safe_load(baseline_file.read_text(encoding="utf-8"))
            except Exception:
                raw = None
            if isinstance(raw, dict):
                p = raw.get("ROLE_PROMPTS")
                if isinstance(p, dict):
                    prompts = {k: v for k, v in p.items() if isinstance(v, str)}
                v = raw.get("ROLE_PERSPECTIVES")
                if isinstance(v, dict):
                    perspectives = {k: v for k, v in v.items() if isinstance(v, str)}
        return {"ROLE_PROMPTS": prompts, "ROLE_PERSPECTIVES": perspectives}

    def _save_yaml(self, data: dict[str, Any]) -> None:
        """Write the data dict back to the YAML file."""
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        self.data_file.write_text(
            yaml.dump(data, default_flow_style=False, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    @staticmethod
    def _apply_perspective_additions(
        data: dict[str, Any], role_key: str, additions: list[str],
    ) -> tuple[list[str], list[str]]:
        """Append perspective additions to a ROLE_PERSPECTIVES entry in the data dict."""
        perspectives: dict[str, str] = data.get("ROLE_PERSPECTIVES", {})
        current = perspectives.get(role_key, "")

        # Collect existing sentences for dedup.  A pure substring check missed
        # paraphrases ("always evaluate feedback loops" vs "for each feedback
        # loop, define metric/detection/threshold"), which is how the same
        # instruction ended up in the perspective three times.
        existing_parts: set[str] = set()
        existing_tokens: list[set[str]] = []
        for sentence in re.split(r"(?<=[.!?。！？])\s+", current):
            stripped = sentence.strip().strip('"').strip("'")
            if stripped:
                existing_parts.add(stripped.lower())
                existing_tokens.append(_token_set(stripped))

        applied: list[str] = []
        skipped: list[str] = []

        for addition in additions:
            normalized = addition.strip().rstrip('". ').rstrip("'. ")
            if not normalized:
                continue
            normalized_tokens = _token_set(normalized)
            # Exact/containment match, or a paraphrase close enough to be noise.
            already_present = normalized.lower() in existing_parts or any(
                normalized.lower() in part for part in existing_parts
            )
            if not already_present and normalized_tokens:
                already_present = any(
                    _jaccard(normalized_tokens, tokens) >= _DUPLICATE_SIMILARITY
                    for tokens in existing_tokens
                )
            if already_present:
                skipped.append(addition)
            else:
                text = addition.strip().rstrip('"').rstrip()
                if not text.endswith("."):
                    text += "."
                # Append to current perspective
                if current and not current.endswith(" "):
                    current = current + " " + text
                else:
                    current = current + text
                existing_parts.add(normalized.lower())
                if normalized_tokens:
                    existing_tokens.append(normalized_tokens)
                applied.append(addition)

        if applied:
            perspectives[role_key] = current
            data["ROLE_PERSPECTIVES"] = perspectives

        return applied, skipped

    @staticmethod
    def _apply_framework_changes(
        data: dict[str, Any], role_key: str, changes: list[str],
    ) -> tuple[list[str], list[str]]:
        """Append framework changes to a ROLE_PROMPTS entry in the data dict."""
        prompts: dict[str, str] = data.get("ROLE_PROMPTS", {})
        current = prompts.get(role_key, "")

        applied: list[str] = []
        skipped: list[str] = []

        for change in changes:
            if change in current:
                skipped.append(change)
            else:
                # Insert before the {perspective} placeholder
                marker = "{perspective}"
                idx = current.find(marker)
                if idx != -1:
                    insertion = change + "\n\n"
                    current = current[:idx] + insertion + current[idx:]
                else:
                    # No placeholder found — append at end
                    current = current + "\n" + change
                applied.append(change)

        if applied:
            prompts[role_key] = current
            data["ROLE_PROMPTS"] = prompts

        return applied, skipped

    def revert(self) -> dict[str, Any]:
        """Revert roles_data.yaml to the last committed version (git checkout).

        Returns:
            Dict with ``reverted`` boolean.
        """
        import subprocess

        result = subprocess.run(
            ["git", "checkout", "--", str(self.data_file)],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return {"reverted": True}
        return {
            "reverted": False,
            "error": result.stderr or result.stdout,
        }
