"""ForgeCouncil discussion engine — multi-model parallel discussion + synthesis."""

from __future__ import annotations

import asyncio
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


class CouncilEngine:
    """Orchestrates multi-model council discussions."""

    # Default model mapping via cc-switch local proxy
    DEFAULT_MODELS: dict[ModelTier, str] = {
        ModelTier.FAST: "claude-sonnet-4-6",
        ModelTier.STRONG: "claude-opus-4-8",
    }

    # Role-specific perspectives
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

    # System prompts for each role
    ROLE_PROMPTS: dict[AgentRole, str] = {
        AgentRole.ARCHITECT: """You are a System Architect in a technical council discussion.
Your job is to evaluate proposals from a system design perspective.
{perspective}
Be concise but thorough. State your position clearly with reasoning.""",
        AgentRole.DEVELOPER: """You are a Senior Software Developer in a technical council discussion.
Your job is to evaluate proposals from an implementation perspective.
{perspective}
Be concise but thorough. State your position clearly with reasoning.""",
        AgentRole.SECURITY: """You are a Security Architect in a technical council discussion.
Your job is to evaluate proposals from a security perspective.
{perspective}
Be concise but thorough. State your position clearly with reasoning.""",
        AgentRole.REVIEWER: """You are The Opponent — a critical reviewer in a technical council discussion.
Your job is to find flaws, gaps, and unstated assumptions in the discussion.
{perspective}
Be concise but thorough. State your position clearly with reasoning.""",
        AgentRole.DEVOPS: """You are a DevOps Engineer in a technical council discussion.
Your job is to evaluate proposals from an operational perspective.
{perspective}
Be concise but thorough. State your position clearly with reasoning.""",
        AgentRole.PRODUCT: """You are a Product Manager in a technical council discussion.
Your job is to evaluate proposals from a user and business perspective.
{perspective}
Be concise but thorough. State your position clearly with reasoning.""",
        AgentRole.RESEARCHER: """You are a Researcher in a technical council discussion.
Your job is to evaluate proposals based on evidence, precedents, and alternatives.
{perspective}
Be concise but thorough. State your position clearly with reasoning.""",
        AgentRole.QA: """You are a QA Engineer in a technical council discussion.
Your job is to evaluate proposals from a testing and quality perspective.
{perspective}
Be concise but thorough. State your position clearly with reasoning.""",
    }

    SYNTHESIZER_PROMPT = """You are the Council Lead synthesizing a multi-perspective technical discussion.

Your job is to:
1. Identify areas of agreement across all perspectives
2. Identify genuine disagreements and explain the trade-offs
3. Provide a clear recommendation with confidence level
4. Note any risks or open questions

Format as markdown with clear sections. Be decisive — the council trusts you to make the call."""

    def __init__(
        self,
        proxy_url: str = "http://127.0.0.1:15721",
        api_key: str | None = None,
    ):
        self.proxy_url = proxy_url
        # cc-switch proxy manages auth internally; use dummy key if env var is
        # "PROXY_MANAGED" or empty (the proxy does not forward the key to
        # upstream).
        raw_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        if raw_key in ("PROXY_MANAGED", "", "sk-dummy"):
            self.api_key = "x"
        else:
            self.api_key = raw_key
        self.client = AsyncAnthropic(api_key=self.api_key, base_url=proxy_url)

    def create_member(
        self,
        role: AgentRole,
        tier: ModelTier = ModelTier.FAST,
        perspective: str = "",
    ) -> CouncilMember:
        """Create a council member with the given role and model tier."""
        model_id = self.DEFAULT_MODELS[tier]
        perspective = perspective or self.ROLE_PERSPECTIVES.get(role, "")
        system_prompt = self.ROLE_PROMPTS[role].format(perspective=perspective)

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
    ) -> DiscussionSession:
        """Create a discussion session with the given topic and roles."""
        members = [self.create_member(role) for role in roles]
        return DiscussionSession(topic=topic, members=members, mode=mode)

    async def _call_model(
        self,
        member: CouncilMember,
        prompt: str,
        max_tokens: int = 4096,
    ) -> str:
        """Call a single model with the given prompt."""
        response = await self.client.messages.create(
            model=member.model.model_id,
            max_tokens=max_tokens,
            system=member.system_prompt,
            messages=[{"role": "user", "content": prompt}],
        )
        # Response may contain ThinkingBlock and/or TextBlock
        texts = []
        for block in response.content:
            if hasattr(block, "text"):
                texts.append(block.text)
            elif hasattr(block, "thinking"):
                texts.append(block.thinking)
        return "\n".join(texts) if texts else "[empty response]"

    async def _round(
        self,
        session: DiscussionSession,
        round_number: int,
    ) -> DiscussionRound:
        """Execute one round of discussion."""
        # Build prompt with context from previous rounds
        previous = ""
        if round_number > 1 and session.rounds:
            previous_parts = []
            for prev_round in session.rounds:
                for member_id, response in prev_round.responses.items():
                    member = next((m for m in session.members if m.id == member_id), None)
                    if member:
                        previous_parts.append(f"[{member.role.value}]: {response}")
            previous = "\n\n".join(previous_parts)

        # Build per-member prompts and call each in parallel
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
        responses = await asyncio.gather(*tasks, return_exceptions=True)

        round_data = DiscussionRound(round_number=round_number)
        for member, response in zip(session.members, responses):
            if isinstance(response, Exception):
                round_data.responses[member.id] = f"[ERROR: {response}]"
            else:
                round_data.responses[member.id] = response

        return round_data

    async def _synthesize(self, session: DiscussionSession) -> str:
        """Synthesize all discussion rounds into a final recommendation."""
        # Collect all responses
        all_responses = []
        for round_data in session.rounds:
            for member_id, response in round_data.responses.items():
                member = next((m for m in session.members if m.id == member_id), None)
                if member:
                    all_responses.append(
                        f"[{member.role.value}]: {response}"
                    )

        transcript = "\n\n".join(all_responses)

        synthesis_prompt = (
            f"Topic: {session.topic}\n\n"
            f"Full discussion transcript:\n{transcript}\n\n"
            f"Provide your synthesis now."
        )

        # Use the strongest model for synthesis with the synthesizer system prompt
        strong_member = next(
            (m for m in session.members if m.model.model_id == self.DEFAULT_MODELS[ModelTier.STRONG]),
            session.members[0],
        )

        response = await self.client.messages.create(
            model=strong_member.model.model_id,
            max_tokens=8192,
            system=self.SYNTHESIZER_PROMPT,
            messages=[{"role": "user", "content": synthesis_prompt}],
        )
        texts = []
        for block in response.content:
            if hasattr(block, "text"):
                texts.append(block.text)
            elif hasattr(block, "thinking"):
                texts.append(block.thinking)
        return "\n".join(texts) if texts else "[empty synthesis]"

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
        return session
