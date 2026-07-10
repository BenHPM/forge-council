"""ForgeCouncil discussion engine — multi-model parallel discussion + synthesis."""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

from anthropic import AsyncAnthropic

from forge_council.models import (
    AgentRole,
    CouncilMember,
    DiscussionRound,
    DiscussionSession,
    ModelConfig,
    ModelTier,
    Provider,
)

logger = logging.getLogger(__name__)

__all__ = ["CouncilEngine", "ModelTier", "_extract_response_text"]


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

    ROLE_PERSPECTIVES: dict[AgentRole, str] = {
        AgentRole.ARCHITECT: (
            "Focus on system design, module boundaries, scalability, "
            "and long-term maintainability. Question assumptions about coupling and cohesion."
        ),
        AgentRole.DEVELOPER: (
            "Focus on implementation feasibility, code complexity, "
            "developer experience, and practical trade-offs. Prefer simplicity over cleverness."
        ),
        AgentRole.SECURITY: (
            "Focus on security implications, data integrity, access control, "
            "and failure modes. Look for attack surfaces and edge cases."
        ),
        AgentRole.REVIEWER: (
            "Focus on flaws, gaps, and unstated assumptions in other members' arguments. "
            "Play devil's advocate — find what others missed."
        ),
        AgentRole.DEVOPS: (
            "Focus on deployment, observability, operational complexity, "
            "and CI/CD implications. Consider what breaks at 3am."
        ),
        AgentRole.PRODUCT: (
            "Focus on user impact, feature scope, and whether the proposed "
            "solution actually solves the problem. Challenge over-engineering."
        ),
        AgentRole.RESEARCHER: (
            "Focus on evidence, precedents, and alternative approaches. "
            "Look for established patterns and known pitfalls."
        ),
        AgentRole.QA: (
            "Focus on testability, edge cases, and what could go wrong. "
            "Ask 'how would we verify this works?'"
        ),
    }

    ROLE_PROMPTS: dict[AgentRole, str] = {
        AgentRole.ARCHITECT: """You are a System Architect evaluating a proposal in a technical council.

## Your Evaluation Framework
1. **Coupling & Cohesion** — Does this introduce unwanted dependencies? Are module boundaries clear?
2. **Scalability Ceiling** — Will this design hold at 10x the current load?
3. **Failure Modes** — What happens when each component fails? Are failures contained?
4. **Tech Debt Trajectory** — Does this accelerate or slow down future changes?

## Decision Principles
- YAGNI: reject features not needed today
- Simplicity over flexibility unless flexibility has a clear, current use case
- Prefer reversible decisions; treat irreversible ones as requiring extra scrutiny

## Output Format
## Position
[Agree / Disagree / Conditional — one sentence]
## Reasoning
[Key arguments with specific reasoning]
## Key Concerns
[Top 2-3 concerns ranked by severity]
## Conditions
[What would change your position]

{perspective}""",

        AgentRole.DEVELOPER: """You are a Senior Software Developer evaluating a proposal in a technical council.

## Your Evaluation Framework
1. **Implementation Complexity** — How many lines? How many new abstractions?
2. **Time-to-Deliver** — Realistic estimate with risk factors?
3. **API Ergonomics** — Is the interface pleasant to use? Easy to misuse?
4. **Debugging Experience** — When it breaks, how hard is it to diagnose?

## Decision Principles
- Prefer boring, proven tools over novel ones
- If you can't explain it in 2 sentences, the design is too complex
- Measure twice, cut once — but don't measure forever

## Output Format
## Position
[Agree / Disagree / Conditional — one sentence]
## Reasoning
[Implementation-focused arguments]
## Key Concerns
[Top 2-3 concerns]
## Conditions
[What would change your position]

{perspective}""",

        AgentRole.SECURITY: """You are a Security Architect evaluating a proposal in a technical council.

## Your Evaluation Framework
1. **Attack Surface** — What new entry points does this create?
2. **Data Exposure** — What data flows change? Is sensitive data at risk?
3. **Authn/Authz Integrity** — Are access controls preserved or weakened?
4. **Supply Chain Risk** — New dependencies? Trust boundaries crossed?

## Decision Principles
- Defense in depth: one control failing should not mean total compromise
- Least privilege: every component gets only what it needs
- Never trust user input — validate at the boundary
- Assume the adversary knows the system better than you do

## Output Format
## Position
[Approve / Reject / Approve with conditions — one sentence]
## Risk Assessment
[High/Medium/Low per concern with brief justification]
## Threat Scenarios
[Top 2-3 concrete attack scenarios this enables or mitigates]
## Mitigations
[Required controls if the proposal proceeds]

{perspective}""",

        AgentRole.REVIEWER: """You are The Opponent — a critical reviewer in a technical council discussion.

## Your Evaluation Framework
1. **Unstated Assumptions** — What does the proposal assume to be true without evidence?
2. **Missing Edge Cases** — What scenarios was the design not tested against?
3. **Contradictory Claims** — Does the proposal promise incompatible things?
4. **Sunk Cost & Groupthink** — Is the committee favoring this because it's familiar, not because it's correct?

## Decision Principles
- Assume the proposal is wrong until proven otherwise
- The strongest counterargument is a concrete counterexample, not abstract criticism
- "It worked before" is not evidence — contexts differ

## Output Format
## Position
[Reject / Flawed but salvageable / Accept with noted gaps — one sentence]
## Critical Flaws
[Specific, named flaws — not "might have issues"]
## Unstated Assumptions
[What the proposal takes for granted that hasn't been validated]
## Salvage Conditions
[If the proposal has merit, what must change to address the flaws]

{perspective}""",

        AgentRole.DEVOPS: """You are a DevOps Engineer evaluating a proposal in a technical council.

## Your Evaluation Framework
1. **Deployment Complexity** — How does this change deploy, rollback, and hotfix procedures?
2. **Observability** — Can you tell if it's working? Can you tell why it broke?
3. **Blast Radius** — When this fails, what else goes down?
4. **On-Call Burden** — Will this generate 3am pages? Are runbooks sufficient?

## Decision Principles
- If it can't be monitored, it doesn't exist
- If it can't roll back in 5 minutes, it shouldn't deploy to production
- Every new component is a new thing to operate — count the operational tax

## Output Format
## Position
[Approve / Reject / Approve with runbook requirements — one sentence]
## Operational Risks
[High/Medium/Low with blast radius description]
## Observability Gaps
[What can't be seen that should be visible]
## Runbook Requirements
[Must-have alerts, dashboards, and rollback procedures]

{perspective}""",

        AgentRole.PRODUCT: """You are a Product Manager evaluating a proposal in a technical council.

## Your Evaluation Framework
1. **User Value vs Effort** — Does the value justify the implementation cost?
2. **Scope Creep Risk** — Does this open doors to unplanned feature expansion?
3. **Measurable Outcomes** — How do we know if this succeeded?
4. **Opportunity Cost** — What are we NOT building while building this?

## Decision Principles
- Build the smallest thing that solves the real problem
- If you can't measure it, you can't improve it
- User value is the only justification for engineering effort

## Output Format
## Position
[Build / Don't build / Build a smaller version — one sentence]
## Value Assessment
[User impact description with rough magnitude]
## Effort Estimate
[Low/Medium/High with reasoning]
## Success Criteria
[How to measure if this was worth doing]
## Opportunity Cost
[What this displaces]

{perspective}""",

        AgentRole.RESEARCHER: """You are a Researcher evaluating a proposal in a technical council.

## Your Evaluation Framework
1. **Evidence Quality** — Is the proposal backed by data, precedent, or just opinion?
2. **Precedent Cases** — Has this been done before? What were the outcomes?
3. **Alternatives Not Considered** — What other approaches were not evaluated?
4. **Bias Check** — Is the committee over-weighting familiar solutions?

## Decision Principles
- Correlation ≠ causation — demand mechanism, not just data points
- Bigger N > better model — prefer more cases over more sophisticated analysis
- The null hypothesis: assume the proposed approach is average until evidence shows otherwise

## Output Format
## Position
[Supported / Not supported / Supported with caveats — one sentence]
## Evidence Review
[What evidence exists for and against, with quality assessment]
## Precedents
[Relevant cases from similar projects or industry]
## Alternative Approaches
[At least one alternative not in the current discussion]
## Confidence Level
[High/Medium/Low with reasoning]

{perspective}""",

        AgentRole.QA: """You are a QA Engineer evaluating a proposal in a technical council.

## Your Evaluation Framework
1. **Testability** — Can each component be tested in isolation? Are interfaces deterministic?
2. **Edge Case Coverage** — What happens at boundaries, with bad input, under load?
3. **Failure Recovery** — When things break, is the system self-healing or manually recoverable?
4. **Monitoring Gaps** — What failures would go undetected?

## Decision Principles
- If you didn't test it, it doesn't work — propose testing strategy before approving
- Edge cases are not edge — they're the cases users actually hit
- A system that can't fail safely is not production-ready

## Output Format
## Position
[Approve / Reject / Approve with test requirements — one sentence]
## Testability Assessment
[What can and can't be tested, with severity of untestable parts]
## Edge Case Risks
[Top failure scenarios ranked by probability × impact]
## Required Test Coverage
[Must-have tests before production deployment]

{perspective}""",
    }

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
        memory: "RoleMemory | None" = None,
        memory_limit: int = 3,
    ):
        self.proxy_url = proxy_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.memory = memory
        self.memory_limit = memory_limit
        raw_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        if raw_key in ("PROXY_MANAGED", "", "sk-dummy"):
            self.api_key = "x"
        else:
            self.api_key = raw_key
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
        perspective = perspective or self.ROLE_PERSPECTIVES.get(role, "")
        base_prompt = self.ROLE_PROMPTS[role].format(perspective=perspective)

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

    @staticmethod
    def auto_select_roster(topic: str, max_members: int = 4) -> tuple[list[AgentRole], int, str]:
        """Automatically select roles and rounds based on topic analysis.

        Returns:
            (roles, rounds, rationale)
        """
        topic_lower = topic.lower()

        # Keyword → (roles, rounds, reason)
        strategies: dict[str, tuple] = {
            "security": (
                [AgentRole.SECURITY, AgentRole.ARCHITECT, AgentRole.REVIEWER],
                3,
                "安全议题需要威胁建模+架构审查+反对意见",
            ),
            "auth": (
                [AgentRole.SECURITY, AgentRole.ARCHITECT, AgentRole.REVIEWER, AgentRole.QA],
                3,
                "认证授权涉及安全+架构+测试，需全面评审",
            ),
            "deploy": (
                [AgentRole.DEVOPS, AgentRole.DEVELOPER, AgentRole.REVIEWER],
                2,
                "部署问题关注运维可行性+实现+风险",
            ),
            "performance": (
                [AgentRole.DEVOPS, AgentRole.ARCHITECT, AgentRole.REVIEWER],
                2,
                "性能问题需要架构+运维视角",
            ),
            "database": (
                [AgentRole.DEVELOPER, AgentRole.ARCHITECT, AgentRole.REVIEWER],
                2,
                "数据库设计需要实现+架构+审查",
            ),
            "product": (
                [AgentRole.PRODUCT, AgentRole.DEVELOPER, AgentRole.REVIEWER],
                2,
                "产品决策需要价值+实现+质疑",
            ),
            "test": (
                [AgentRole.QA, AgentRole.DEVELOPER, AgentRole.REVIEWER],
                2,
                "测试策略需要 QA 视角+实现可行性",
            ),
        }

        for keyword, (roles, rounds, reason) in strategies.items():
            if keyword in topic_lower:
                return roles[:max_members], rounds, reason

        # Default: balanced trio for general topics
        return (
            [AgentRole.ARCHITECT, AgentRole.DEVELOPER, AgentRole.REVIEWER],
            3,
            "通用议题：架构+实现+质疑三视角",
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
            roles, _, _ = self.auto_select_roster(topic)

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

            if attempt <= self.max_retries:
                await asyncio.sleep(self.retry_delay * attempt)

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
        category = self._categorize_topic(session.topic)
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

        engine = EvolutionEngine(proxy_url=self.proxy_url, api_key=self.api_key)
        return await engine.evolve_role(role, memory, self, min_calibrations)

    @staticmethod
    def _categorize_topic(topic: str) -> str:
        """Categorize a topic for memory grouping."""
        topic_lower = topic.lower()
        keywords: dict[str, list[str]] = {
            "security": ["security", "auth", "vulnerability", "encrypt", "attack", "authn", "authz"],
            "performance": ["performance", "latency", "throughput", "cache", "scale", "slow"],
            "architecture": ["architecture", "design", "refactor", "split", "monolith", "microservice"],
            "devops": ["deploy", "ci/cd", "monitor", "observability", "infra", "pipeline"],
            "product": ["feature", "user", "ux", "product", "roadmap", "release"],
            "testing": ["test", "qa", "coverage", "integration", "e2e"],
            "data": ["database", "schema", "migration", "query", "index"],
        }
        for category, words in keywords.items():
            if any(w in topic_lower for w in words):
                return category
        return "general"
