"""ForgeCouncil discussion engine — multi-model parallel discussion + synthesis."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from anthropic import AsyncAnthropic

from forge_council.config import _normalize_api_key
from forge_council.memory import RoleMemory
from forge_council.models import (
    AgentRole,
    CouncilMember,
    DiscussionRound,
    DiscussionSession,
    Experience,
    ModelConfig,
    ModelTier,
)
from forge_council.roles import ROLE_PERSPECTIVES, ROLE_PROMPTS

logger = logging.getLogger(__name__)

__all__ = ["CouncilEngine", "ModelTier"]


def _extract_response_text(response: Any) -> str:
    """Extract text content from an Anthropic API response."""
    texts = []
    for block in response.content:
        if hasattr(block, "text"):
            texts.append(block.text)
        elif hasattr(block, "thinking"):
            texts.append(block.thinking)
    return "\n".join(texts) if texts else "[empty response]"


class CouncilEngine:
    """Orchestrates multi-model council discussions."""

    DEFAULT_MODELS: dict[ModelTier, str] = {
        ModelTier.FAST: "claude-sonnet-4-6",
        ModelTier.STRONG: "claude-opus-4-8",
    }

    # Default timeouts (seconds) per model call
    DEFAULT_TIMEOUT: int = 120
    DEFAULT_MAX_RETRIES: int = 2
    DEFAULT_RETRY_DELAY: float = 2.0

    # Backward-compatible aliases — defined in forge_council.roles
    ROLE_PERSPECTIVES = ROLE_PERSPECTIVES  # type: ignore[misc]
    ROLE_PROMPTS = ROLE_PROMPTS  # type: ignore[misc]

    SYNTHESIZER_PROMPT = """You are the Council Lead synthesizing a multi-perspective technical discussion.

Your job is to:
1. Identify areas of genuine agreement across all perspectives
2. Identify genuine disagreements and explain the trade-offs with specific reasoning
3. Provide a clear recommendation with confidence level and explicit conditions
4. Note any risks or open questions that no role addressed

## Output Format
## Summary
[One paragraph: what was discussed and the core tension]
## Areas of Agreement
[Bullet points — what all or most roles agree on]
## Key Trade-offs
[Disagreements with the reasoning from each side]
## Recommendation
[Clear decision with confidence level (High/Medium/Low) and conditions]
## Action Items
[Concrete next steps, if any]
## Risks
[Unaddressed concerns or assumptions to validate]

Format as markdown with clear sections. Be decisive — the council trusts you to make the call."""

    def __init__(
        self,
        proxy_url: str = "http://127.0.0.1:15721",
        api_key: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: float = DEFAULT_RETRY_DELAY,
        memory: RoleMemory | None = None,
        memory_limit: int = 3,
    ):
        self.proxy_url = proxy_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.memory = memory
        self.memory_limit = memory_limit
        self.api_key = _normalize_api_key(api_key)
        self.client = AsyncAnthropic(api_key=self.api_key, base_url=proxy_url)

    def _build_memory_context(self, role: AgentRole) -> str:
        """Build a memory context block from role's past experiences."""
        if self.memory is None:
            return ""

        experiences = self.memory.load_for_role(role, limit=self.memory_limit)
        if not experiences:
            return ""

        lines = ["## Your Past Evaluations", ""]
        for exp in experiences:
            outcome_label = {
                "confirmed": "Adopted",
                "rejected": "Rejected",
                "partial": "Partially Adopted",
                "superseded": "Superseded",
                "unknown": "Unresolved",
            }.get(exp.outcome or "unknown", "Unknown")

            lines.append(f"- **[{exp.topic}]** → {exp.position}")
            lines.append(f"  Outcome: {outcome_label}")
            if exp.outcome_notes:
                lines.append(f"  Note: {exp.outcome_notes}")
            lines.append("")

        return "\n".join(lines) + "\n"

    def create_member(
        self,
        role: AgentRole,
        tier: ModelTier = ModelTier.FAST,
        perspective: str = "",
    ) -> CouncilMember:
        """Create a council member with the given role and model tier."""
        model_id = self.DEFAULT_MODELS[tier]
        perspective = perspective or ROLE_PERSPECTIVES.get(role, "")
        base_prompt = ROLE_PROMPTS[role].format(perspective=perspective)

        # Inject memory context if available (L1: role memory)
        memory_block = self._build_memory_context(role)
        if memory_block:
            system_prompt = f"{memory_block}\n{base_prompt}"
        else:
            system_prompt = base_prompt

        return CouncilMember(
            role=role,
            model=ModelConfig(
                model_id=model_id,
                base_url=self.proxy_url,
                api_key=self.api_key,
            ),
            system_prompt=system_prompt,
            perspective=perspective,
        )

    def build_session(
        self,
        topic: str,
        roles: list[AgentRole],
        mode: str = "standard",
        default_tier: ModelTier = ModelTier.FAST,
        auto_roster: bool = False,
    ) -> DiscussionSession:
        """Create a discussion session with the given topic and roles.

        If auto_roster=True, ignores the roles parameter and selects
        specialists based on topic keywords.
        """
        if auto_roster:
            roles, _, _ = auto_select_roster(topic)

        members = [self.create_member(role, tier=default_tier) for role in roles]
        return DiscussionSession(topic=topic, members=members, mode=mode)

    async def _call_model(
        self,
        member: CouncilMember,
        prompt: str,
        max_tokens: int = 4096,
    ) -> str:
        """Call a single model with retry and timeout handling."""
        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 2):
            try:
                response = await asyncio.wait_for(
                    self.client.messages.create(
                        model=member.model.model_id,
                        max_tokens=max_tokens,
                        system=member.system_prompt,
                        messages=[{"role": "user", "content": prompt}],
                    ),
                    timeout=self.timeout,
                )
                return _extract_response_text(response)

            except asyncio.TimeoutError:
                last_error = TimeoutError(
                    f"Model call timed out after {self.timeout}s (attempt {attempt}/{self.max_retries + 1})"
                )
                logger.warning("[%s] timeout on attempt %d", member.role.value, attempt)

            except Exception as exc:
                last_error = exc
                logger.warning(
                    "[%s] error on attempt %d: %s", member.role.value, attempt, exc
                )
                # Don't retry non-retryable errors (auth, bad request)
                retryable = isinstance(exc, (
                    asyncio.TimeoutError,
                    ConnectionError,
                    OSError,
                ))
                if not retryable:
                    break

            if attempt <= self.max_retries:
                await asyncio.sleep(self.retry_delay * (2 ** (attempt - 1)))

        raise last_error or RuntimeError("Model call failed with no error recorded")

    async def _round(
        self,
        session: DiscussionSession,
        round_number: int,
    ) -> DiscussionRound:
        """Execute one round of discussion."""
        previous = ""
        if round_number > 1 and session.rounds:
            previous_parts = []
            for prev_round in session.rounds:
                for member_id, response in prev_round.responses.items():
                    member = next((m for m in session.members if m.id == member_id), None)
                    if member:
                        previous_parts.append(f"[{member.role.value}]: {response}")
            previous = "\n\n".join(previous_parts)

        async def _call_with_context(member: CouncilMember) -> str:
            if previous:
                prompt = (
                    f"Discussion Round {round_number} on: {session.topic}\n\n"
                    f"Previous discussion:\n{previous}\n\n"
                    f"Now provide YOUR refined perspective as {member.role.value}:\n"
                    "(You may revise your position based on others' arguments, or stand firm with stronger reasoning.)"
                )
            else:
                prompt = (
                    f"Please provide your perspective on the following topic.\n\n"
                    f"Topic: {session.topic}\n\n"
                    f"Be concise but thorough. State your position clearly with reasoning."
                )
            return await self._call_model(member, prompt)

        tasks = [_call_with_context(m) for m in session.members]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        round_data = DiscussionRound(round_number=round_number)
        error_count = 0
        for member, result in zip(session.members, results):
            if isinstance(result, Exception):
                round_data.responses[member.id] = ""
                round_data.errors[member.id] = str(result)
                error_count += 1
            else:
                round_data.responses[member.id] = result

        # All members failed — escalate so caller knows
        if error_count == len(session.members):
            errors_summary = "; ".join(f"{m.role.value}: {round_data.errors[m.id]}" for m in session.members)
            raise RuntimeError(
                f"All {len(session.members)} members failed in round {round_number}: {errors_summary}"
            )

        return round_data

    async def _synthesize(self, session: DiscussionSession) -> str:
        """Synthesize all discussion rounds into a final recommendation."""
        all_responses = []
        has_any_response = False
        for round_data in session.rounds:
            for member_id, response in round_data.responses.items():
                member = next((m for m in session.members if m.id == member_id), None)
                if member and response.strip():
                    all_responses.append(f"[{member.role.value}]: {response}")
                    has_any_response = True

        if not has_any_response:
            raise RuntimeError("No valid responses from any member — cannot synthesize")

        transcript = "\n\n".join(all_responses)

        synthesis_prompt = (
            f"Topic: {session.topic}\n\n"
            f"Full discussion transcript:\n{transcript}\n\n"
            f"Provide your synthesis now."
        )

        strong_member = next(
            (m for m in session.members if m.model.model_id == self.DEFAULT_MODELS[ModelTier.STRONG]),
            session.members[0],
        )

        response = await asyncio.wait_for(
            self.client.messages.create(
                model=strong_member.model.model_id,
                max_tokens=8192,
                system=self.SYNTHESIZER_PROMPT,
                messages=[{"role": "user", "content": synthesis_prompt}],
            ),
            timeout=self.timeout,
        )
        return _extract_response_text(response)

    async def discuss(
        self,
        session: DiscussionSession,
        rounds: int = 3,
    ) -> DiscussionSession:
        """Run a full discussion and return the completed session."""
        for i in range(1, rounds + 1):
            round_data = await self._round(session, i)
            session.rounds.append(round_data)

        session.synthesis = await self._synthesize(session)

        # L1: Auto-record experiences for each member's last round response
        if self.memory is not None and session.rounds:
            self._record_experiences(session)

        return session

    def _record_experiences(self, session: DiscussionSession) -> None:
        """Record each member's final-round response as an experience (L1).

        Only records successful (non-error) responses.
        """
        if not session.rounds:
            return

        last_round = session.rounds[-1]
        category = categorize_topic(session.topic)
        recorded = 0

        for member in session.members:
            response = last_round.responses.get(member.id, "")
            # Skip empty responses and error entries
            if not response or not response.strip():
                continue
            if member.id in last_round.errors:
                continue

            # Extract a 1-2 sentence summary of the key argument
            summary = response.strip().split("\n")[0][:200]

            experience = Experience(
                role=member.role,
                topic=session.topic[:100],
                topic_category=category,
                position=summary,
                reasoning_summary=summary,
                session_id=session.id,
            )
            self.memory.record(experience)
            recorded += 1

        if recorded < len(session.members):
            logger.info(
                "Recorded %d/%d experiences for session %s (others had errors)",
                recorded, len(session.members), session.id,
            )

    async def _async_evolve_role(
        self,
        role: AgentRole,
        memory: "RoleMemory",
        min_calibrations: int = 5,
    ) -> "EvolutionReport | None":
        """Async wrapper for EvolutionEngine.evolve_role (for CLI use)."""
        from forge_council.evolution import EvolutionEngine

        engine = EvolutionEngine(client=self.client, model=self.DEFAULT_MODELS[ModelTier.STRONG])
        return await engine.evolve_role(role, memory, self, min_calibrations)
