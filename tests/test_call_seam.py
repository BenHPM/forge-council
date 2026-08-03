#!/usr/bin/env python3
"""Regression tests for the shared reliability seam (_call_with_reliability).

Every model call — member responses, synthesis, meta-review, summarization —
must route through the same seam so timeout, retry, backoff, and the circuit
breaker apply uniformly.  These tests verify the previously-bypassed paths
(synthesis/meta-review/summarize) now record failures to the circuit breaker.
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock

from forge_council.engine import CouncilEngine
from forge_council.models import AgentRole, DiscussionRound


async def _failing_create(**kwargs):
    """Simulate a dead proxy: raises ConnectionError on every call."""
    raise ConnectionError("proxy down")


async def _ok_create(**kwargs):
    """Simulate a healthy proxy: returns a minimal parseable response."""
    block = MagicMock()
    block.text = "ok"
    response = MagicMock()
    response.content = [block]
    return response


def _failing_engine() -> CouncilEngine:
    engine = CouncilEngine()
    engine.client = MagicMock()
    engine.client.messages.create = _failing_create  # type: ignore[assignment]
    engine.max_retries = 0  # single attempt → fast failures
    engine.retry_delay = 0.0
    return engine


def _session_with_response(engine: CouncilEngine) -> object:
    """Build a session with a real round response so synthesize/meta-review
    reach the model-call seam (instead of short-circuiting on empty input)."""
    session = engine.build_session("topic", [AgentRole.ARCHITECT])
    member_id = session.members[0].id
    session.rounds.append(
        DiscussionRound(round_number=1, responses={member_id: "A response from the architect."})
    )
    session.synthesis = "A synthesis."
    return session


class TestCallSeam:
    """All call paths must hit the circuit breaker (previously bypassed)."""

    @pytest.mark.asyncio
    async def test_synthesis_failure_records_to_circuit_breaker(self) -> None:
        engine = _failing_engine()
        session = _session_with_response(engine)
        with pytest.raises(ConnectionError):
            await engine._synthesize(session)
        assert engine._circuit_breaker.failures >= 1, (
            "synthesis bypassed the circuit breaker — must route through the seam"
        )

    @pytest.mark.asyncio
    async def test_meta_review_failure_records_to_circuit_breaker(self) -> None:
        engine = _failing_engine()
        session = _session_with_response(engine)
        mr = await engine._meta_review(session)
        assert engine._circuit_breaker.failures >= 1, (
            "meta-review bypassed the circuit breaker — must route through the seam"
        )
        # Advisory fallback: still returns a minimal MetaReview
        assert mr is not None
        assert mr.next_review_suggestions  # non-empty fallback note

    @pytest.mark.asyncio
    async def test_summarize_failure_records_breaker_and_falls_back(self) -> None:
        engine = _failing_engine()
        member = engine.create_member(AgentRole.ARCHITECT)
        round_data = DiscussionRound(
            round_number=1,
            responses={member.id: "A response long enough to exercise truncation."},
        )
        result = await engine._summarize_round(round_data, [member])
        assert engine._circuit_breaker.failures >= 1, (
            "summarization bypassed the circuit breaker — must route through the seam"
        )
        assert result  # truncation fallback produced output

    @pytest.mark.asyncio
    async def test_repeated_failures_open_circuit_breaker(self) -> None:
        """Five failures on any path open the breaker for ALL paths."""
        engine = _failing_engine()
        session = _session_with_response(engine)
        for _ in range(5):
            with pytest.raises(ConnectionError):
                await engine._synthesize(session)
        assert engine._circuit_breaker.state == "open"
        # Once open, even a member call is refused without hitting the client.
        with pytest.raises(ConnectionError):
            await engine._call_model(session.members[0], "prompt")


class TestHealthCheck:
    """check_health fails fast on a dead proxy and feeds the circuit breaker."""

    @pytest.mark.asyncio
    async def test_healthy_proxy_returns_true(self) -> None:
        engine = CouncilEngine()
        engine.client = MagicMock()
        engine.client.messages.create = _ok_create
        engine._circuit_breaker.record_failure()  # pre-seed one failure
        assert await engine.check_health() is True
        assert engine._circuit_breaker.failures == 0  # success reset it

    @pytest.mark.asyncio
    async def test_dead_proxy_returns_false_and_records_failure(self) -> None:
        engine = _failing_engine()
        assert await engine.check_health() is False
        assert engine._circuit_breaker.failures >= 1

    @pytest.mark.asyncio
    async def test_open_breaker_fails_fast_without_probe(self) -> None:
        engine = _failing_engine()
        for _ in range(5):
            assert await engine.check_health() is False
        assert engine._circuit_breaker.state == "open"
        # Breaker open → no probe; must not raise, just returns False.
        assert await engine.check_health() is False
