"""Calibration — post-discussion self-assessment for expert growth (L2)."""

from __future__ import annotations

import json
import logging
from typing import Any


from forge_council.config import _normalize_api_key, build_async_client, get_output_budgets
from forge_council.engine import CouncilEngine
from forge_council.json_utils import extract_json, extract_response_text
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, DiscussionSession, Experience, ModelTier
from forge_council.model_allocation import resolve_model_id

logger = logging.getLogger(__name__)

__all__ = ["Calibrator", "calibrate_session", "calibrate_all_uncalibrated"]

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

## {outcome_label}
{outcome}

## Your Task
Evaluate whether the expert's position was correct relative to the outcome.

Apply these criteria strictly:
- **confirmed**: The expert's position aligns with the outcome, AND the outcome was correct. Only confirm if there is clear evidence the position was right.
- **rejected**: The expert's CENTRAL recommendation was not adopted, was overruled, or was contradicted by the outcome. Use this even when some supporting details overlap — overlap is not adoption.
- **partial**: The expert's CENTRAL recommendation was adopted only with material modification, or was one of several competing positions that the outcome merged.
- **superseded**: The outcome addressed the topic differently; the position is no longer directly relevant.
- **unknown**: Insufficient evidence to determine either way.

Do NOT use "partial" merely because the outcome discusses the same topic or keeps some of the expert's wording. If the expert's main call and the outcome's main call disagree, that is "rejected".

Be skeptical. Default to "rejected" or "partial" when the position merely agrees with the synthesis without independent correctness — agreement is not expertise. Do not give credit for good reasoning if the conclusion was wrong.

Output ONLY the JSON object below. No preamble, no chain-of-thought, no reasoning, no closing prose. The object must be the first thing in your reply. Choose exactly one value for "outcome" - do not copy the list verbatim.
For "notes", write 2-4 sentences of your OWN evidence-based explanation that cites specifics from the position and the outcome. Never repeat the placeholder text verbatim.
{{"outcome": "<exactly one of: confirmed, rejected, partial, superseded, unknown>", "notes": "<your evidence-based explanation, citing the position and the outcome>"}}"""


class Calibrator:
    """Performs post-discussion calibration of expert judgments."""

    def __init__(
        self,
        proxy_url: str = "http://127.0.0.1:15721",
        api_key: str | None = None,
        model: str | None = None,
        client: Any | None = None,
    ):
        # Follow the tier-alias convention (docs/model-call-conventions.md):
        # resolve through resolve_model_id so alias mode sends bare tier
        # names to cc-switch instead of a hardcoded full Claude ID that
        # pass-through providers 404 on.
        self.model = model or resolve_model_id(ModelTier.SONNET)
        if client is not None:
            self.client = client
        else:
            self.api_key = _normalize_api_key(api_key)
            self.client = build_async_client(proxy_url, self.api_key)

    async def calibrate_session(
        self,
        session: DiscussionSession,
        memory: RoleMemory,
    ) -> dict[str, Any]:
        """Run calibration for all roles in a session.

        Returns a summary of calibration results.
        """
        results: dict[str, Any] = {"session_id": session.id, "calibrations": []}
        # Build the outcome evidence: a caller-supplied real-world result when
        # present, otherwise the council's own synthesis (explicitly labelled as
        # *not* ground truth so the evaluator does not treat agreement as truth).
        outcome_label, outcome = self._outcome_evidence(session)
        results["outcome_source"] = "actual" if (session.actual_outcome or "").strip() else "synthesis"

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
                calibration = await self._calibrate_experience(exp, outcome, outcome_label)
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
        outcome_label: str = "Actual Outcome (council's final recommendation)",
    ) -> dict[str, str]:
        """Ask a role to self-assess against the outcome evidence."""
        prompt = CALIBRATION_PROMPT_TEMPLATE.format(
            role=experience.role.value,
            topic=experience.topic,
            position=experience.position,
            reasoning=experience.reasoning_summary or "Not recorded",
            outcome=outcome_summary,
            outcome_label=outcome_label,
        )

        text = ""
        try:
            response = await self.client.messages.create(
                model=self.model,
                # The cc-switch proxy ignores `thinking={"type": "disabled"}`
                # and sonnet still emits a long `thinking` block on complex
                # prompts (measured up to ~5000+ tokens). With a small
                # max_tokens that thinking eats the whole budget and the JSON
                # text block is never produced → silently collapses to unknown
                # (same failure class as the meta-review P0). max_tokens is
                # only a ceiling — billing is by actual usage — so set it high
                # enough that thinking cannot starve the text block.
                # 2026-09-09: do NOT send the thinking param itself — the
                # proxy ignored it, but strict Anthropic-compat upstreams
                # (e.g. Zhipu, Volcano Ark) reject `thinking.type=disabled`
                # with a 400 InvalidParameter. Omission is the no-op default.
                max_tokens=get_output_budgets()["json"],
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
        except Exception as exc:
            logger.warning("Calibration call failed: %s%s", exc,
                f" | raw output preview: {text[:200]!r}" if text else "")
            # Re-raise instead of returning a fake `unknown` calibration: an
            # API/parse failure is NOT an assessment.  The 2026-09-09 run
            # poisoned 47 experiences by marking them calibrated('unknown')
            # on a provider 400 — uncalibrated experiences retry on the next
            # --all pass; calibrated ones are gone for good.
            preview = text[:500] + ("..." if len(text) > 500 else "")
            raise RuntimeError(
                f"Calibration model call failed: {exc}"
                + (f"\n--- raw output ---\n{preview}" if preview else "")
            ) from exc

    @staticmethod
    def _outcome_evidence(session: DiscussionSession) -> tuple[str, str]:
        """Return ``(label, text)`` for the calibration prompt.

        ``session.actual_outcome`` is the only independent ground truth the
        system can get.  When it is absent, the synthesis is all there is — but
        the prompt must say so, because a judge that believes the council's own
        recommendation is "what actually happened" cannot penalize a dissenting
        expert who later turns out to be right.  That is how 101 calibrations
        produced zero "rejected" verdicts.
        """
        actual = (session.actual_outcome or "").strip()
        if actual:
            return (
                "Actual real-world outcome (ground truth supplied after the fact)",
                actual,
            )
        return (
            "Council's final recommendation (NOT independent ground truth — judge "
            "only whether the expert's central recommendation survived into it)",
            Calibrator._build_outcome_summary(session),
        )

    @staticmethod
    def _build_outcome_summary(session: DiscussionSession) -> str:
        """Build a summary of the session's outcome evidence for calibration.

        Windows BOTH ends of the synthesis.  A head-only window misses the
        verdict: the council's final recommendation almost always lands at the
        END of the synthesis, while the start is topic framing — or, in low-
        quality sessions, the model's own meta-commentary about producing a
        synthesis ("We need produce the Council Lead synthesis...").  A
        2000-char head-only window showed the evaluator only instructions and
        forced a false "unknown" (P3-6 assessment).  The tail carries the
        recommendation, so include it verbatim.
        """
        if not session.synthesis:
            return "No synthesis available."

        if len(session.synthesis) <= 4000:
            return session.synthesis

        return (
            session.synthesis[:2000]
            + "\n[... middle omitted — head for context, tail for the verdict ...]\n"
            + session.synthesis[-2000:]
        )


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


async def calibrate_all_uncalibrated(
    memory: RoleMemory,
    limit: int = 200,
) -> dict[str, Any]:
    """Batch-calibrate every uncalibrated experience across all projects.

    Experiences live in the shared growth DB (cross-project), but the outcome
    evidence — the discussion synthesis — lives in each project's own store.
    Experiences are therefore grouped by ``session_id`` and each session is
    calibrated against its origin project's ``DiscussionStore``, using the
    ``project_name`` recorded at L1 time.

    Sessions whose discussion never produced a synthesis (or whose origin
    store can't be located) are skipped and reported — an experience with no
    outcome evidence can't be calibrated honestly, and a silent skip would
    just recreate the original zero-calibration deadlock.

    Args:
        memory: RoleMemory on the shared growth DB.
        limit: Max uncalibrated experiences to process in one pass.

    Returns:
        A summary dict with ``calibrations``, ``skipped_sessions``, and counts.
    """
    from forge_council.data_dir import resolve_data_dir
    from forge_council.store import DiscussionStore

    uncalibrated = memory.load_uncalibrated(limit=limit)
    if not uncalibrated:
        return {
            "total_uncalibrated": 0,
            "sessions_processed": 0,
            "sessions_skipped": 0,
            "calibrations": [],
            "skipped_sessions": [],
            "note": "No uncalibrated experiences — nothing to calibrate.",
        }

    # Group by session_id so each session is calibrated once against its
    # origin project's store (synthesis lives per-project).
    by_session: dict[str, dict[str, Any]] = {}
    for exp in uncalibrated:
        group = by_session.setdefault(
            exp.session_id,
            {"project_name": exp.project_name, "experiences": []},
        )
        group["experiences"].append(exp)

    calibrator = Calibrator()
    calibrations: list[dict[str, Any]] = []
    skipped_sessions: list[dict[str, str]] = []

    for session_id, group in by_session.items():
        project_name = group["project_name"]
        # Resolve the origin project's store.
        try:
            data_dir = resolve_data_dir(project_name=project_name or None)
            store = DiscussionStore(db_path=data_dir / "forge_council.db")
            session = store.load(session_id)
        except Exception as exc:
            skipped_sessions.append({
                "session_id": session_id,
                "reason": f"origin store unavailable: {exc}",
            })
            continue

        if session is None or not session.synthesis:
            skipped_sessions.append({
                "session_id": session_id,
                "reason": "no synthesis in origin project store — can't calibrate without an outcome",
            })
            continue

        # Window both ends of the synthesis (same head+tail logic as
        # Calibrator._build_outcome_summary) so the final recommendation —
        # which lands at the tail — reaches the evaluator.  A caller-supplied
        # actual outcome wins when present.
        outcome_label, outcome_summary = Calibrator._outcome_evidence(session)

        for exp in group["experiences"]:
            try:
                calibration = await calibrator._calibrate_experience(
                    exp, outcome_summary, outcome_label
                )
                memory.calibrate(exp.id, calibration["outcome"], calibration["notes"])
                calibrations.append({
                    "session_id": session_id,
                    "role": exp.role.value,
                    "topic": exp.topic[:50],
                    "outcome": calibration["outcome"],
                    "notes": calibration["notes"][:100],
                })
            except Exception as exc:
                calibrations.append({
                    "session_id": session_id,
                    "role": exp.role.value,
                    "error": str(exc),
                })

    return {
        "total_uncalibrated": len(uncalibrated),
        "sessions_processed": len(by_session) - len(skipped_sessions),
        "sessions_skipped": len(skipped_sessions),
        "calibrations": calibrations,
        "skipped_sessions": skipped_sessions,
    }
