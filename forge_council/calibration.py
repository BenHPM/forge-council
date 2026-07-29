"""Calibration — post-discussion self-assessment for expert growth (L2)."""

from __future__ import annotations

import json
import logging
from typing import Any

from anthropic import AsyncAnthropic

from forge_council.config import _normalize_api_key
from forge_council.engine import CouncilEngine
from forge_council.json_utils import extract_json, extract_response_text
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, DiscussionSession, Experience

logger = logging.getLogger(__name__)

__all__ = ["Calibrator", "calibrate_session"]

# Prompt for external assessment of the role's position.
# Deliberately neutral — does NOT prime toward charitable self-assessment.
# Uses a third-party framing (the role is evaluated, not self-evaluating)
# to reduce the "be honest, this is for your growth" bias that pushes
# models toward "confirmed/partial" answers.
CALIBRATION_PROMPT_TEMPLATE = """You are an independent evaluator assessing a council expert's past judgment.

## Expert Role
{role}

## The Expert's Previous Position (on topic: {topic})
Position stated: {position}
Reasoning given: {reasoning}

## Actual Outcome (council's final recommendation)
{outcome}

## Your Task
Evaluate whether the expert's position was correct relative to the actual outcome.

Apply these criteria strictly:
- **confirmed**: The expert's position aligns with the outcome, AND the outcome was correct. Only confirm if there is clear evidence the position was right.
- **rejected**: The expert's position was wrong, overruled, or contradicted by the outcome.
- **partial**: Some elements of the position were adopted; others were not or were wrong.
- **superseded**: The outcome addressed the topic differently; the position is no longer directly relevant.
- **unknown**: Insufficient evidence to determine either way.

Be skeptical. Default to "rejected" or "partial" when the position merely agrees with the synthesis without independent correctness — agreement is not expertise. Do not give credit for good reasoning if the conclusion was wrong.

Respond with ONLY a JSON object:
{{"outcome": "confirmed|rejected|partial|superseded|unknown", "notes": "brief, evidence-based explanation"}}"""


class Calibrator:
    """Performs post-discussion calibration of expert judgments."""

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

    async def calibrate_session(
        self,
        session: DiscussionSession,
        memory: RoleMemory,
    ) -> dict[str, Any]:
        """Run calibration for all roles in a session.

        Returns a summary of calibration results.
        """
        results: dict[str, Any] = {"session_id": session.id, "calibrations": []}

        # Build the outcome summary from synthesis
        outcome = self._build_outcome_summary(session)

        # Get experiences recorded during this session
        experiences = [
            exp for exp in memory.load_uncalibrated(limit=50)
            if exp.session_id == session.id
        ]

        if not experiences:
            # No experiences found — this session may not have been recorded with memory enabled
            results["note"] = "No uncalibrated experiences found for this session. Ensure the engine was created with a RoleMemory instance."
            return results

        for exp in experiences:
            try:
                calibration = await self._calibrate_experience(exp, outcome)
                memory.calibrate(exp.id, calibration["outcome"], calibration["notes"])
                results["calibrations"].append({
                    "role": exp.role.value,
                    "topic": exp.topic[:50],
                    "outcome": calibration["outcome"],
                    "notes": calibration["notes"][:100],
                })
            except Exception as exc:
                logger.warning("Calibration failed for experience %s: %s", exp.id, exc)
                results["calibrations"].append({
                    "role": exp.role.value,
                    "error": str(exc),
                })

        return results

    async def _calibrate_experience(
        self,
        experience: Experience,
        outcome_summary: str,
    ) -> dict[str, str]:
        """Ask a role to self-assess against the actual outcome."""
        prompt = CALIBRATION_PROMPT_TEMPLATE.format(
            role=experience.role.value,
            topic=experience.topic,
            position=experience.position,
            reasoning=experience.reasoning_summary or "Not recorded",
            outcome=outcome_summary,
        )

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=256,
                messages=[{"role": "user", "content": prompt}],
            )
            text = extract_response_text(response)

            # Parse JSON from response using robust extractor
            data = extract_json(text)
            outcome = data.get("outcome", "unknown")
            notes = data.get("notes", "")

            # Validate outcome
            valid = {"confirmed", "rejected", "partial", "superseded", "unknown"}
            if outcome not in valid:
                outcome = "unknown"

            return {"outcome": outcome, "notes": notes}
        except (json.JSONDecodeError, Exception) as exc:
            logger.warning("Calibration parse error: %s", exc)
            return {"outcome": "unknown", "notes": f"Parse error: {exc}"}

    @staticmethod
    def _build_outcome_summary(session: DiscussionSession) -> str:
        """Build a brief summary of the session's outcome from synthesis."""
        if not session.synthesis:
            return "No synthesis available."

        # Extract first 500 chars of synthesis as outcome summary
        return session.synthesis[:500] + ("..." if len(session.synthesis) > 500 else "")


async def calibrate_session(
    session_id: str,
    store: Any = None,
    memory: RoleMemory | None = None,
) -> dict[str, Any]:
    """Convenience function: calibrate a session by ID.

    Args:
        session_id: The discussion session ID to calibrate.
        store: DiscussionStore instance (created if None).
        memory: RoleMemory instance (created if None).

    Returns:
        Calibration results dict.
    """
    if store is None:
        from forge_council.store import DiscussionStore
        store = DiscussionStore()

    if memory is None:
        memory = RoleMemory()  # Shared cross-project growth DB

    session = store.load(session_id)
    if session is None:
        return {"error": f"Session {session_id} not found"}

    calibrator = Calibrator()
    return await calibrator.calibrate_session(session, memory)
