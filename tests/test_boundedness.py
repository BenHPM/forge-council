#!/usr/bin/env python3
"""Regression tests for review boundedness (P1 item 3).

Every discussion is now architecturally bounded instead of relying on an
external wall-clock kill:
- ``DiscussionSession.completion`` — "complete" | "partial" | "failed" is a
  first-class state consumers can branch on.
- ``discussion_timeout`` — a whole-discussion deadline that stops cleanly on
  expiry and still synthesizes from the rounds that completed.
- ``response_budget_words`` — a protocol-level output budget injected into
  every member prompt.
- ``was_partial`` on a round — a degraded round is explicit, not implicit.
"""

from __future__ import annotations

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock

from forge_council.engine import CouncilEngine
from forge_council.models import AgentRole, DiscussionRound, DiscussionSession
from forge_council.store import DiscussionStore


async def _ok_create(**kwargs):
    """Simulate a healthy proxy: returns a minimal parseable response."""
    block = MagicMock()
    block.text = "ok"
    response = MagicMock()
    response.content = [block]
    return response


async def _slow_create(**kwargs):
    """Simulate a proxy that answers, but slowly (~50ms per call)."""
    await asyncio.sleep(0.05)
    block = MagicMock()
    block.text = "slow response"
    response = MagicMock()
    response.content = [block]
    return response


def _engine(**kwargs) -> CouncilEngine:
    engine = CouncilEngine(**kwargs)
    engine.client = MagicMock()
    engine.max_retries = 0  # single attempt → fast failures
    engine.retry_delay = 0.0
    return engine


def _session(engine: CouncilEngine, roles: list[AgentRole]) -> DiscussionSession:
    return engine.build_session("topic", roles)


class TestRoundBoundedness:
    """_round marks was_partial when a member degrades."""

    @pytest.mark.asyncio
    async def test_partial_round_when_one_member_fails(self) -> None:
        async def call_model(member, prompt, **kwargs):
            if member.role == AgentRole.SECURITY:
                raise ConnectionError("proxy blip for SecurityArchitect")
            return "architect response"

        engine = _engine()
        engine._call_model = call_model
        session = _session(engine, [AgentRole.ARCHITECT, AgentRole.SECURITY])
        round_data = await engine._round(session, 1)
        assert round_data.was_partial is True
        assert round_data.errors  # the failed member is recorded
        assert len(round_data.responses) == len(session.members)

    @pytest.mark.asyncio
    async def test_complete_round_when_all_members_succeed(self) -> None:
        async def call_model(member, prompt, **kwargs):
            return "response"

        engine = _engine()
        engine._call_model = call_model
        session = _session(engine, [AgentRole.ARCHITECT, AgentRole.SECURITY])
        round_data = await engine._round(session, 1)
        assert round_data.was_partial is False
        assert not round_data.errors


class TestProtocolOutputBudget:
    """response_budget_words injects a bounded-scope instruction into prompts."""

    @pytest.mark.asyncio
    async def test_budget_phrase_injected(self) -> None:
        captured: dict = {}

        async def spy_create(**kwargs):
            captured["prompt"] = kwargs.get("messages", [{}])[0].get("content", "")
            return await _ok_create(**kwargs)

        engine = _engine(response_budget_words=200)
        engine.client.messages.create = spy_create
        session = _session(engine, [AgentRole.ARCHITECT])
        await engine._round(session, 1)
        assert "within 200 words" in captured["prompt"]

    @pytest.mark.asyncio
    async def test_no_budget_by_default(self) -> None:
        """Legacy behavior: no budget instruction unless explicitly set."""
        captured: dict = {}

        async def spy_create(**kwargs):
            captured["prompt"] = kwargs.get("messages", [{}])[0].get("content", "")
            return await _ok_create(**kwargs)

        engine = _engine()
        engine.client.messages.create = spy_create
        session = _session(engine, [AgentRole.ARCHITECT])
        await engine._round(session, 1)
        assert "within" not in captured["prompt"]


class TestSessionCompletion:
    """completion is a first-class partial/failed/complete state."""

    @pytest.mark.asyncio
    async def test_full_success_is_complete(self) -> None:
        engine = _engine()
        engine.client.messages.create = _ok_create
        engine._synthesize = AsyncMock(return_value="synthesis")
        engine._meta_review = AsyncMock(return_value=None)
        session = _session(engine, [AgentRole.ARCHITECT, AgentRole.SECURITY])
        await engine.discuss(session, rounds=2)
        assert session.completion == "complete"
        assert session.partial_reasons == []

    @pytest.mark.asyncio
    async def test_member_failure_marks_session_partial(self) -> None:
        async def call_model(member, prompt, **kwargs):
            if member.role == AgentRole.SECURITY:
                raise ConnectionError("proxy blip")
            return "architect response"

        engine = _engine()
        engine._call_model = call_model
        engine._synthesize = AsyncMock(return_value="synthesis")
        engine._meta_review = AsyncMock(return_value=None)
        session = _session(engine, [AgentRole.ARCHITECT, AgentRole.SECURITY])
        await engine.discuss(session, rounds=2)
        assert session.completion == "partial"
        assert any("SecurityArchitect" in r for r in session.partial_reasons)
        # Degraded discussion still produced a usable synthesis
        assert session.synthesis == "synthesis"

    @pytest.mark.asyncio
    async def test_all_members_failed_marks_failed_and_raises(self) -> None:
        async def fail_create(**kwargs):
            raise ConnectionError("proxy down")

        engine = _engine()
        engine.client.messages.create = fail_create
        session = _session(engine, [AgentRole.ARCHITECT])
        with pytest.raises(RuntimeError, match="All 1 members failed"):
            await engine.discuss(session, rounds=1)
        # The caller's session reference reflects the failure.
        assert session.completion == "failed"
        assert session.partial_reasons


class TestL1FailLoud:
    """L1 experience recording failure must surface, not silently starve L2/L3."""

    @pytest.mark.asyncio
    async def test_l1_recording_failure_marks_partial_and_preserves_result(self) -> None:
        """A growth-DB write failure during L1 marks the session partial with a
        specific reason (loud + persisted) instead of crashing the discussion or
        swallowing the failure."""
        engine = _engine()
        engine.client.messages.create = _ok_create
        engine._synthesize = AsyncMock(return_value="synthesis")
        engine._meta_review = AsyncMock(return_value=None)
        memory = MagicMock()
        memory.record.side_effect = RuntimeError("growth DB locked")
        engine.memory = memory
        session = _session(engine, [AgentRole.ARCHITECT, AgentRole.SECURITY])
        await engine.discuss(session, rounds=2)
        # Loud: the session carries the exact reason (persisted downstream).
        assert session.completion == "partial"
        assert any("L1" in r and "recording" in r for r in session.partial_reasons)
        # Not silent: record was actually attempted.
        memory.record.assert_called()
        # The completed discussion is preserved despite the L1 failure.
        assert session.synthesis == "synthesis"
        assert len(session.rounds) == 2

    @pytest.mark.asyncio
    async def test_l1_success_stays_complete(self) -> None:
        """With a healthy memory, a clean discussion stays 'complete'."""
        engine = _engine()
        engine.client.messages.create = _ok_create
        engine._synthesize = AsyncMock(return_value="synthesis")
        engine._meta_review = AsyncMock(return_value=None)
        memory = MagicMock()
        memory.record.return_value = "exp-id"
        engine.memory = memory
        session = _session(engine, [AgentRole.ARCHITECT])
        await engine.discuss(session, rounds=1)
        assert session.completion == "complete"
        assert session.partial_reasons == []


class TestDiscussionDeadline:
    """discussion_timeout stops cleanly and synthesizes from completed rounds."""

    @pytest.mark.asyncio
    async def test_deadline_stops_early_and_still_synthesizes(self) -> None:
        engine = _engine(discussion_timeout=0.02)
        engine.client.messages.create = _slow_create  # ~50ms per round
        engine._synthesize = AsyncMock(return_value="synthesis-after-stop")
        engine._meta_review = AsyncMock(return_value=None)
        session = _session(engine, [AgentRole.ARCHITECT])
        await engine.discuss(session, rounds=3)
        # Only round 1 completed before the deadline; the rest were skipped.
        assert len(session.rounds) == 1
        assert session.completion == "partial"
        assert any("budget" in r for r in session.partial_reasons)
        # The partial result is still synthesized and returned.
        assert session.synthesis == "synthesis-after-stop"

    @pytest.mark.asyncio
    async def test_no_deadline_is_unbounded(self) -> None:
        """Default: discussion_timeout=None preserves unbounded behavior."""
        engine = _engine()
        assert engine.discussion_timeout is None
        engine.client.messages.create = _ok_create
        engine._synthesize = AsyncMock(return_value="synthesis")
        engine._meta_review = AsyncMock(return_value=None)
        session = _session(engine, [AgentRole.ARCHITECT])
        await engine.discuss(session, rounds=3)
        assert len(session.rounds) == 3
        assert session.completion == "complete"


class TestBoundednessPersistence:
    """completion/partial_reasons/was_partial survive a save → load round-trip."""

    def test_roundtrip_partial_session(self, tmp_path) -> None:
        store = DiscussionStore(db_path=tmp_path / "test.db")

        engine = _engine()
        session = engine.build_session("topic", [AgentRole.ARCHITECT])
        session.completion = "partial"
        session.partial_reasons = ["Round 2: SecurityArchitect failed — proxy blip"]
        session.rounds.append(
            DiscussionRound(
                round_number=1,
                responses={session.members[0].id: "response"},
                was_partial=False,
            )
        )
        session.rounds.append(
            DiscussionRound(
                round_number=2,
                responses={session.members[0].id: "response"},
                errors={"missing": "proxy blip"},
                was_partial=True,
            )
        )

        store.save(session)
        loaded = store.load(session.id)

        assert loaded is not None
        assert loaded.completion == "partial"
        assert loaded.partial_reasons == session.partial_reasons
        assert loaded.rounds[1].was_partial is True
        assert loaded.rounds[0].was_partial is False

    def test_roundtrip_complete_session_defaults(self, tmp_path) -> None:
        store = DiscussionStore(db_path=tmp_path / "test.db")
        engine = _engine()
        session = engine.build_session("topic", [AgentRole.ARCHITECT])

        store.save(session)
        loaded = store.load(session.id)

        assert loaded is not None
        assert loaded.completion == "complete"
        assert loaded.partial_reasons == []
