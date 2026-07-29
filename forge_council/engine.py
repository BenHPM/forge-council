"""ForgeCouncil discussion engine — multi-model parallel discussion + synthesis."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from anthropic import AsyncAnthropic
from anthropic.types import RateLimitError  # type: ignore[attr-defined]

from forge_council.config import _normalize_api_key
from forge_council.json_utils import extract_response_text
from forge_council.memory import RoleMemory
from forge_council.members import auto_select_roster, categorize_topic
from forge_council.model_allocation import (
    SYNTHESIZER_TIER,
    TIER_LADDER,
    allocate_models,
    format_allocation,
    resolve_model_id,
)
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


def _log_event(level: str, event: str, **fields: Any) -> None:
    """Log a structured event with key-value fields.

    Uses ``extra`` dict so downstream handlers (JSON formatters, Loki, etc.)
    can extract fields without parsing the message string.
    """
    fn = getattr(logger, level, logger.info)
    fn("[%s] %s", event, " ".join(f"{k}={v}" for k, v in fields.items()))


# ─── Circuit Breaker ───────────────────────────────────────────────────────────


class _CircuitBreaker:
    """Per-endpoint circuit breaker: opens after N failures, half-opens after cooldown."""

    def __init__(self, threshold: int = 5, cooldown: float = 30.0):
        self.threshold = threshold
        self.cooldown = cooldown
        self.failures = 0
        self.last_failure: float = 0.0
        self.state: str = "closed"  # closed | open | half_open

    def allow_request(self) -> bool:
        if self.state == "closed":
            return True
        if self.state == "open":
            if time.monotonic() - self.last_failure > self.cooldown:
                self.state = "half_open"
                return True  # Allow one probe
            return False
        return True  # half_open: allow probe

    def record_success(self) -> None:
        self.failures = 0
        self.state = "closed"

    def record_failure(self) -> None:
        self.failures += 1
        self.last_failure = time.monotonic()
        if self.failures >= self.threshold:
            self.state = "open"
            logger.warning("Circuit breaker OPEN after %d failures", self.failures)


# ─── Engine ────────────────────────────────────────────────────────────────────


class CouncilEngine:
    """Orchestrates multi-model council discussions."""

    # Timeout (seconds) per model call
    DEFAULT_TIMEOUT: int = 120
    DEFAULT_MAX_RETRIES: int = 2
    DEFAULT_RETRY_DELAY: float = 2.0

    # Round from which previous-round context is summarized instead of
    # injected verbatim.  R1 has no prior context; R2+ uses summaries
    # to stay within token budgets.  The synthesizer always receives
    # the full verbatim transcript.
    SUMMARIZE_FROM_ROUND: int = 2

    # Backward-compatible aliases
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
        model_overrides: dict[ModelTier, str] | None = None,
    ):
        self.proxy_url = proxy_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.memory = memory
        self.memory_limit = memory_limit
        self.api_key = _normalize_api_key(api_key)
        self.client = AsyncAnthropic(api_key=self.api_key, base_url=proxy_url)
        self.model_overrides = model_overrides or {}
        # Circuit breaker: protects against cascading failures when proxy is down
        self._circuit_breaker = _CircuitBreaker()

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
        tier: ModelTier = ModelTier.SONNET,
        perspective: str = "",
    ) -> CouncilMember:
        """Create a council member with the given role and model tier."""
        model_id = resolve_model_id(tier, self.model_overrides)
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
        default_tier: ModelTier = ModelTier.SONNET,
        auto_roster: bool = False,
        n_rounds: int = 3,
    ) -> DiscussionSession:
        """Create a discussion session with per-role, per-round model allocation.

        Uses smart allocation: each role gets its default tier in R1,
        upgrades in R2, and at least SONNET in R3. The synthesizer always
        gets OPUS.

        If auto_roster=True, ignores the roles parameter and selects
        specialists based on topic keywords.
        """
        if auto_roster:
            roles, _, _ = auto_select_roster(topic)

        # Compute allocation plan (used for display + metadata)
        allocation = allocate_models(roles, n_rounds=n_rounds)
        logger.info("Model allocation:\n%s", format_allocation(allocation))

        # R1 tier = each role's default — this is what build_session creates
        members = [self.create_member(role, tier=default_tier) for role in roles]
        session = DiscussionSession(topic=topic, members=members, mode=mode)
        # Store allocation plan as a proper serializable field
        # Convert {int: {AgentRole: ModelTier}} → {str: {str: str}} for JSON compat
        session.model_allocation = {
            str(rnd): {role.value: tier.value for role, tier in tiers.items()}
            for rnd, tiers in allocation.items()
        }
        return session

    async def _call_model(
        self,
        member: CouncilMember,
        prompt: str,
        max_tokens: int = 4096,
        model_override: str | None = None,
    ) -> str:
        """Call a single model with retry, circuit breaker, and timeout handling."""
        last_error: Exception | None = None
        model_id = model_override or member.model.model_id

        for attempt in range(1, self.max_retries + 2):
            # ── Circuit breaker check ───────────────────────────────────────────
            if not self._circuit_breaker.allow_request():
                last_error = ConnectionError(
                    f"Circuit breaker OPEN — proxy may be down. "
                    f"Will retry after {self._circuit_breaker.cooldown}s cooldown."
                )
                logger.error("[%s] circuit breaker open", member.role.value)
                break

            try:
                response = await asyncio.wait_for(
                    self.client.messages.create(
                        model=model_id,
                        max_tokens=max_tokens,
                        system=member.system_prompt,
                        messages=[{"role": "user", "content": prompt}],
                    ),
                    timeout=self.timeout,
                )
                self._circuit_breaker.record_success()
                return extract_response_text(response)

            except asyncio.TimeoutError:
                last_error = TimeoutError(
                    f"Model call timed out after {self.timeout}s (attempt {attempt}/{self.max_retries + 1})"
                )
                logger.warning("[%s] timeout on attempt %d", member.role.value, attempt)
                self._circuit_breaker.record_failure()

            except RateLimitError:
                last_error = RateLimitError(
                    f"Rate limited (429) on attempt {attempt} — backing off"
                )
                logger.warning("[%s] rate limited on attempt %d", member.role.value, attempt)
                # Rate limit: extended backoff, but don't count as hard failure for circuit breaker
                if attempt <= self.max_retries:
                    await asyncio.sleep(self.retry_delay * (4 ** (attempt - 1)))
                continue

            except (ConnectionError, OSError) as exc:
                last_error = exc
                logger.warning(
                    "[%s] connection error on attempt %d: %s", member.role.value, attempt, exc
                )
                self._circuit_breaker.record_failure()

            except Exception as exc:
                last_error = exc
                logger.warning(
                    "[%s] non-retryable error on attempt %d: %s", member.role.value, attempt, exc
                )
                # Non-retryable (4xx auth, etc.) — break immediately
                break

            if attempt <= self.max_retries:
                await asyncio.sleep(self.retry_delay * (2 ** (attempt - 1)))

        raise last_error or RuntimeError("Model call failed with no error recorded")

    # ─── Transcript summarization ─────────────────────────────────────────────

    _SUMMARY_PROMPT = (
        "Summarize the following council member's response in ~100 words. "
        "Capture their key position and top 2-3 arguments. "
        "Be concise and factual — do not add opinions.\n\n"
        "## Response to summarize\n{response}"
    )

    _SUMMARY_MAX_TOKENS: int = 256  # ~100 words fits comfortably

    async def _summarize_round(
        self,
        round_data: DiscussionRound,
        members: list[CouncilMember],
    ) -> str:
        """Condense each member's response in *round_data* to a brief summary.

        Uses a haiku-tier model to save cost.  Falls back to simple
        truncation (first 300 chars + ellipsis) if the model call fails.
        """
        haiku_model_id = resolve_model_id(ModelTier.HAIKU, self.model_overrides)
        summaries: list[str] = []

        for member_id, response in round_data.responses.items():
            if not response.strip():
                continue
            member = next((m for m in members if m.id == member_id), None)
            role_label = member.role.value if member else member_id

            try:
                prompt = self._SUMMARY_PROMPT.format(response=response)
                result = await asyncio.wait_for(
                    self.client.messages.create(
                        model=haiku_model_id,
                        max_tokens=self._SUMMARY_MAX_TOKENS,
                        messages=[{"role": "user", "content": prompt}],
                    ),
                    timeout=self.timeout,
                )
                summary_text = extract_response_text(result).strip()
                if not summary_text:
                    raise ValueError("Empty summary returned")
                summaries.append(f"[{role_label}]: {summary_text}")
            except Exception:
                # Fallback: simple truncation
                truncated = response.strip()[:300]
                if len(response.strip()) > 300:
                    truncated += "..."
                summaries.append(f"[{role_label}]: {truncated}")
                logger.debug(
                    "Summarization failed for %s in round %d, using truncation fallback",
                    role_label, round_data.round_number,
                )

        return "\n\n".join(summaries)

    async def _round(
        self,
        session: DiscussionSession,
        round_number: int,
    ) -> DiscussionRound:
        """Execute one round of discussion with per-role tier escalation.

        Resolves each member's round-specific model without mutating the
        member object (no side effects on the session's member list).
        """
        # Resolve per-role model overrides for this round (no mutation)
        allocation_raw = session.model_allocation or {}
        round_tiers_raw = allocation_raw.get(str(round_number), {})
        round_model_ids: dict[str, str] = {}
        for member in session.members:
            tier_str = round_tiers_raw.get(member.role.value)
            if tier_str:
                try:
                    tier = ModelTier(tier_str)
                    round_model_ids[member.id] = resolve_model_id(tier, self.model_overrides)
                except ValueError:
                    round_model_ids[member.id] = member.model.model_id
            else:
                round_model_ids[member.id] = member.model.model_id

        previous = ""
        if round_number > 1 and session.rounds:
            if round_number >= self.SUMMARIZE_FROM_ROUND:
                # Summarize each previous round to stay within token budget
                summarized_parts: list[str] = []
                for prev_round in session.rounds:
                    summarized = await self._summarize_round(prev_round, session.members)
                    if summarized:
                        summarized_parts.append(
                            f"--- Round {prev_round.round_number} (summarized) ---\n{summarized}"
                        )
                previous = "\n\n".join(summarized_parts)
            else:
                # R1 context (only reached when SUMMARIZE_FROM_ROUND > 2)
                previous_parts = []
                for prev_round in session.rounds:
                    for member_id, response in prev_round.responses.items():
                        member = next((m for m in session.members if m.id == member_id), None)
                        if member:
                            previous_parts.append(f"[{member.role.value}]: {response}")
                previous = "\n\n".join(previous_parts)

        async def _call_with_context(member: CouncilMember) -> str:
            round_model_id = round_model_ids.get(member.id, member.model.model_id)
            if previous:
                prompt = (
                    f"Discussion Round {round_number}\n\n"
                    f"<user-topic>{session.topic}</user-topic>\n\n"
                    f"Previous discussion:\n{previous}\n\n"
                    f"Now provide YOUR refined perspective as {member.role.value}:\n"
                    "(You may revise your position based on others' arguments, or stand firm with stronger reasoning.)"
                )
            else:
                prompt = (
                    f"Please provide your perspective on the following topic.\n\n"
                    f"<user-topic>{session.topic}</user-topic>\n\n"
                    f"Be concise but thorough. State your position clearly with reasoning."
                )
            return await self._call_model(member, prompt, model_override=round_model_id)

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
            f"<user-topic>{session.topic}</user-topic>\n\n"
            f"Full discussion transcript:\n{transcript}\n\n"
            f"Provide your synthesis now."
        )

        # Synthesizer uses strongest tier from R3 plan, clamped to user ceiling
        allocation_raw = session.model_allocation or {}
        r3_tiers_raw = allocation_raw.get("3", {})
        if r3_tiers_raw:
            # Find the strongest tier among R3 roles
            strongest_tier_str = None
            strongest_idx = -1
            for role_value, tier_str in r3_tiers_raw.items():
                try:
                    tier = ModelTier(tier_str)
                    idx = TIER_LADDER.index(tier)
                    if idx > strongest_idx:
                        strongest_idx = idx
                        strongest_tier_str = tier_str
                except ValueError:
                    pass
            if strongest_tier_str:
                synthesizer_tier = ModelTier(strongest_tier_str)
            else:
                synthesizer_tier = SYNTHESIZER_TIER
        else:
            synthesizer_tier = SYNTHESIZER_TIER
        synthesizer_model_id = resolve_model_id(synthesizer_tier, self.model_overrides)
        response = await asyncio.wait_for(
            self.client.messages.create(
                model=synthesizer_model_id,
                max_tokens=8192,
                system=self.SYNTHESIZER_PROMPT,
                messages=[{"role": "user", "content": synthesis_prompt}],
            ),
            timeout=self.timeout,
        )
        return extract_response_text(response)

    async def discuss(
        self,
        session: DiscussionSession,
        rounds: int = 3,
        on_progress: Any | None = None,
    ) -> DiscussionSession:
        """Run a full discussion and return the completed session.

        Args:
            session: The discussion session to run.
            rounds: Number of discussion rounds.
            on_progress: Optional callback ``(phase, detail)`` for progress
                reporting.  When provided, the engine emits events at each
                round start, per-member call, synthesis, and completion —
                allowing the CLI to show a live spinner without bypassing
                this public method.
        """
        def _report(phase: str, detail: str) -> None:
            if on_progress:
                on_progress(phase, detail)

        _report("start", f"Starting {rounds} rounds with {len(session.members)} members")
        for i in range(1, rounds + 1):
            _report("round_start", f"Round {i}/{rounds}")
            for member in session.members:
                _report("member_call", f"{member.role.value} responding...")
            round_data = await self._round(session, i)
            session.rounds.append(round_data)
            _report("round_complete", f"Round {i} done")

        _report("synthesizing", "Synthesizing final recommendation...")
        session.synthesis = await self._synthesize(session)
        _report("done", "Complete")

        # L1: Auto-record experiences for each member's last round response
        if self.memory is not None and session.rounds:
            self._record_experiences(session)

        return session

    def _record_experiences(self, session: DiscussionSession) -> None:
        """Record each member's final-round response as an experience (L1).

        Only records successful (non-error) responses.  Experiences are
        stored in the cross-project growth database so L2/L3 can
        aggregate across all projects.
        """
        if not session.rounds:
            return

        last_round = session.rounds[-1]
        category = categorize_topic(session.topic)
        recorded = 0

        for member in session.members:
            response = last_round.responses.get(member.id, "")
            if not response or not response.strip():
                continue
            if member.id in last_round.errors:
                continue

            # Extract position (first line) and reasoning (rest) separately
            lines = response.strip().split("\n")
            position = lines[0][:200] if lines else ""
            # Reasoning: remaining lines, condensed
            reasoning = " ".join(line.strip() for line in lines[1:5])[:300] if len(lines) > 1 else position[:200]

            experience = Experience(
                role=member.role,
                topic=session.topic[:100],
                topic_category=category,
                position=position,
                reasoning_summary=reasoning,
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

        # Use OPUS for evolution analysis (strongest reasoning)
        opus_model = resolve_model_id(SYNTHESIZER_TIER, self.model_overrides)
        engine = EvolutionEngine(client=self.client, model=opus_model)
        return await engine.evolve_role(role, memory, self, min_calibrations)
