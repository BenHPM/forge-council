"""Evolution — analyze calibration history to improve expert prompts (L3)."""

from __future__ import annotations

import json
import logging
from collections import Counter
from typing import Any

from anthropic import AsyncAnthropic

from forge_council.config import _normalize_api_key
from forge_council.engine import CouncilEngine
from forge_council.json_utils import extract_json, extract_response_text
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, Experience
from forge_council.roles import ROLE_PERSPECTIVES

logger = logging.getLogger(__name__)

__all__ = ["EvolutionReport", "EvolutionEngine"]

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
