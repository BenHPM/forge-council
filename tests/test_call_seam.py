#!/usr/bin/env python3
"""Regression tests for the shared reliability seam (_call_with_reliability).

Every model call — member responses, synthesis, meta-review, summarization —
must route through the same seam so timeout, retry, backoff, and the circuit
breaker apply uniformly.  These tests verify the previously-bypassed paths
(synthesis/meta-review/summarize) now record failures to the circuit breaker.
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from forge_council.engine import CouncilEngine, describe_proxy_failure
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


class TestMetaReviewDiagnostics:
    """P0: a failed meta-review must be diagnosable, not silently degraded.

    The old fallback stored only the exception string and returned the
    misleading "manual review recommended" note, which read like a normal
    outcome. The diagnostic fallback now preserves the raw model output (or
    call error) in raw_response and tags it with META_REVIEW_ERROR so the CLI
    and any other consumer can distinguish a real failure from a clean no-op.
    """

    async def _meta_review_with(self, engine: CouncilEngine):
        session = _session_with_response(engine)
        return await engine._meta_review(session)

    @pytest.mark.asyncio
    async def test_parse_failure_preserves_raw_output(self) -> None:
        """A non-JSON model response must be kept for diagnosis, not lost."""
        engine = CouncilEngine()
        engine.client = MagicMock()

        async def _chain_of_thought_create(**kwargs):
            block = MagicMock()
            block.text = "We need answer as meta-reviewer. Need produce JSON. Let's parse..."  # no JSON
            response = MagicMock()
            response.content = [block]
            return response

        engine.client.messages.create = _chain_of_thought_create
        engine.max_retries = 0
        engine.retry_delay = 0.0

        mr = await self._meta_review_with(engine)
        assert mr.raw_response.startswith("META_REVIEW_ERROR:")
        # The raw model output survives so the failure is diagnosable.
        assert "We need answer as meta-reviewer" in mr.raw_response
        assert "--- raw output ---" in mr.raw_response
        # Fallback structure: empty coverage + an explicit failure note.
        assert mr.covered_dimensions == []
        assert any("self-check failed" in s for s in mr.next_review_suggestions)

    @pytest.mark.asyncio
    async def test_call_failure_is_distinct_from_parse_failure(self) -> None:
        """A dead proxy must not look like a parse failure (and vice versa)."""
        engine = _failing_engine()
        mr = await self._meta_review_with(engine)
        assert mr.raw_response.startswith("META_REVIEW_ERROR:")
        assert "proxy down" in mr.raw_response
        # No raw output exists on a call failure — must not fabricate a preview.
        assert "--- raw output ---" not in mr.raw_response

    @pytest.mark.asyncio
    async def test_meta_review_uses_sonnet_tier(self) -> None:
        """P0: meta-review must route through the sonnet tier (haiku returned
        non-JSON on every production call), and stay overridable."""
        engine = CouncilEngine()
        engine.client = MagicMock()
        seen_models: list[str] = []

        async def _capture_create(**kwargs):
            seen_models.append(kwargs.get("model"))
            block = MagicMock()
            block.text = (
                '{"covered_dimensions": [{"name": "security", "display_name": "Security", '
                '"covered_by": ["SystemArchitect"]}], "skipped_dimensions": [], '
                '"unintentional_gaps": [], "next_review_suggestions": [], '
                '"gut_feelings": []}'
            )
            response = MagicMock()
            response.content = [block]
            return response

        engine.client.messages.create = _capture_create
        engine.max_retries = 0
        with patch("forge_council.config.use_tier_aliases", return_value=False):
            await self._meta_review_with(engine)

        assert seen_models == ["claude-sonnet-4-6"], (
            f"meta-review must use sonnet by default, got {seen_models}"
        )

    @pytest.mark.asyncio
    async def test_prose_then_json_repairs_with_correction(self) -> None:
        """When the model answers in prose, the corrective retry must recover
        the JSON (feeding the prose back so the model repairs its output)."""
        engine = CouncilEngine()
        engine.client = MagicMock()
        calls: list[dict] = []

        async def _prose_then_json(**kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                block = MagicMock()
                block.text = "Let me analyze this discussion carefully. The synthesis covers architecture well, but I think there are gaps in execution reliability and security considerations that were not fully addressed. We should recommend adding an execution-reliability role and a security architect to the roster."  # no JSON at all
            else:
                block = MagicMock()
                block.text = '{"covered_dimensions": [{"name": "security", "status": "covered", "covered_by": ["SecurityArchitect"]}], "skipped_dimensions": [], "unintentional_gaps": [], "next_review_suggestions": ["Add an execution-reliability role."], "gut_feelings": []}'
            response = MagicMock()
            response.content = [block]
            return response

        engine.client.messages.create = _prose_then_json
        engine.max_retries = 0
        engine.retry_delay = 0.0

        mr = await self._meta_review_with(engine)

        # Two model calls happened; the retry replayed the prose + correction.
        assert len(calls) == 2, f"expected a corrective retry, got {len(calls)} calls"
        assert mr.next_review_suggestions == ["Add an execution-reliability role."]
        # The correction turn must be present in the second call's messages.
        assert any("was not valid JSON" in m["content"] for m in calls[1]["messages"])
        # No META_REVIEW_ERROR prefix — the repair succeeded.
        assert not mr.raw_response.startswith("META_REVIEW_ERROR:")

    @pytest.mark.asyncio
    async def test_prose_twice_still_preserves_raw_output(self) -> None:
        """Two consecutive prose answers still fall back diagnostically (the
        retry is not infinite) — raw output must be preserved, not lost."""
        engine = CouncilEngine()
        engine.client = MagicMock()
        call_count = {"n": 0}

        async def _always_prose(**kwargs):
            call_count["n"] += 1
            block = MagicMock()
            block.text = "This discussion seems balanced. I might suggest considering more security coverage next time."
            response = MagicMock()
            response.content = [block]
            return response

        engine.client.messages.create = _always_prose
        engine.max_retries = 0
        engine.retry_delay = 0.0

        mr = await self._meta_review_with(engine)
        assert mr.raw_response.startswith("META_REVIEW_ERROR:")
        assert "This discussion seems balanced" in mr.raw_response
        # Exactly two attempts (initial + one correction), then diagnostic fallback.
        assert call_count["n"] == 2


class TestMetaReviewCliWarning:
    """P0: the CLI must surface a meta-review failure loudly instead of
    printing only the misleading 'manual review recommended' note."""

    def test_print_results_warns_on_meta_review_failure(self, capsys) -> None:
        from forge_council.cli import _print_results
        from forge_council.models import CouncilMember, DiscussionSession, MetaReview, ModelConfig

        member = CouncilMember(
            role=AgentRole.ARCHITECT,
            model=ModelConfig(model_id="claude-sonnet-4-6"),
            system_prompt="",
        )
        session = DiscussionSession(
            topic="T",
            members=[member],
            rounds=[DiscussionRound(round_number=1, responses={member.id: "R"})],
            synthesis="S",
            meta_review=MetaReview(
                raw_response="META_REVIEW_ERROR: Expecting value: line 1 column 1 (char 0)\n--- raw output ---\ngarbage"
            ),
        )
        _print_results(session)
        out = capsys.readouterr().out
        assert "元评审失败" in out
        assert "Expecting value" in out
        # The root cause must be visible, not just a vague manual-review note.
        assert "raw output preview" in out

    def test_print_results_no_warning_on_success(self, capsys) -> None:
        """A healthy meta-review must not show the failure warning."""
        from forge_council.cli import _print_results
        from forge_council.models import CouncilMember, DiscussionSession, MetaReview, ModelConfig

        member = CouncilMember(
            role=AgentRole.ARCHITECT,
            model=ModelConfig(model_id="claude-sonnet-4-6"),
            system_prompt="",
        )
        session = DiscussionSession(
            topic="T",
            members=[member],
            rounds=[DiscussionRound(round_number=1, responses={member.id: "R"})],
            synthesis="S",
            meta_review=MetaReview(
                covered_dimensions=[],
                raw_response='{"covered_dimensions": []}',
                next_review_suggestions=["Consider adding an execution-reliability role."],
            ),
        )
        _print_results(session)
        out = capsys.readouterr().out
        assert "元评审失败" not in out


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

    @pytest.mark.asyncio
    async def test_dead_proxy_reason_points_at_the_proxy(self) -> None:
        engine = _failing_engine()
        assert await engine.check_health() is False
        assert "cannot reach the proxy" in engine.health_failure_reason

    @pytest.mark.asyncio
    async def test_upstream_rejection_is_not_called_unreachable(self) -> None:
        """A 400 from the provider used to be reported as "the proxy is unreachable",
        which sent the reader to check a proxy that was up and serving. 2026-10-02:
        cc-switch's provider wanted an x-opencode-session header; the message cost an
        hour of pointing at the wrong layer."""
        import anthropic

        response = MagicMock()
        response.status_code = 400
        engine = CouncilEngine()
        engine.client = MagicMock()
        engine.client.messages.create = AsyncMock(
            side_effect=anthropic.APIStatusError(
                "400 - Request is missing x-opencode-session", response=response, body=None
            )
        )
        assert await engine.check_health() is False
        reason = engine.health_failure_reason
        assert "upstream rejected the request" in reason
        assert "HTTP 400" in reason
        assert "unreachable" not in reason

    def test_describe_proxy_failure_covers_the_layers(self) -> None:
        import anthropic

        response = MagicMock()
        response.status_code = 503
        assert "cannot reach the proxy" in describe_proxy_failure(
            ConnectionError("refused"), "http://127.0.0.1:15721"
        )
        assert "HTTP 503" in describe_proxy_failure(
            anthropic.APIStatusError("bad gateway", response=response, body=None),
            "http://127.0.0.1:15721",
        )
        assert "did not answer in time" in describe_proxy_failure(
            TimeoutError("timed out"), "http://127.0.0.1:15721"
        )


class TestTruncationMarker:
    """A max_tokens stop means the response was cut mid-stream. HOS-Ralph
    2026-09-08: a synthesis was silently truncated mid-sentence and nothing
    flagged it — truncation must be visible downstream."""

    @pytest.mark.asyncio
    async def test_max_tokens_stop_appends_marker(self) -> None:
        engine = CouncilEngine()
        engine.client = MagicMock()

        async def _truncated_create(**kwargs):
            block = MagicMock()
            block.text = "half a sentenc"
            response = MagicMock()
            response.content = [block]
            response.stop_reason = "max_tokens"
            return response

        engine.client.messages.create = _truncated_create  # type: ignore[assignment]
        text = await engine._call_with_reliability(
            "some-model", messages=[{"role": "user", "content": "hi"}]
        )
        assert "truncated" in text
        assert "half a sentenc" in text

    @pytest.mark.asyncio
    async def test_normal_stop_has_no_marker(self) -> None:
        engine = CouncilEngine()
        engine.client = MagicMock()
        engine.client.messages.create = _ok_create  # type: ignore[assignment]
        text = await engine._call_with_reliability(
            "some-model", messages=[{"role": "user", "content": "hi"}]
        )
        assert "truncated" not in text


class TestEmptyResponse:
    """A silent empty reply must fail the call, not become a fake position.

    2026-10-04: the cc-connect review stored a member's Round-1 slot as the
    16-char "[empty response]" placeholder and reported the round as clean
    (was_partial=0, no error).  The member's whole first-round position was
    lost, and it only surfaced later when L2 calibration described the note
    as "largely empty in Round 1".  The seam now notices emptiness itself.
    """

    def _empty_response(self):
        response = MagicMock()
        response.content = []
        response.stop_reason = "end_turn"
        return response

    def _text_response(self, text: str = "a real position"):
        block = MagicMock()
        block.text = text
        response = MagicMock()
        response.content = [block]
        response.stop_reason = "end_turn"
        return response

    def test_is_empty_response_classifies(self) -> None:
        from forge_council.json_utils import is_empty_response

        assert is_empty_response(self._empty_response()) is True

        blank = MagicMock()
        blank_block = MagicMock()
        blank_block.text = "   \n  "
        blank.content = [blank_block]
        assert is_empty_response(blank) is True

        assert is_empty_response(self._text_response()) is False

        # A thinking-only block still counts as content (matches extract_response_text).
        thinking = MagicMock(spec=[])  # no `text` attribute
        thinking.thinking = "deliberation"
        resp = MagicMock()
        resp.content = [thinking]
        assert is_empty_response(resp) is False

    @pytest.mark.asyncio
    async def test_empty_response_is_retried_then_succeeds(self) -> None:
        """A transient empty reply retries and does not trip the breaker."""
        engine = CouncilEngine()
        engine.client = MagicMock()
        engine.max_retries = 2
        engine.retry_delay = 0.0
        calls = {"n": 0}

        async def _create(**kwargs):
            calls["n"] += 1
            return self._empty_response() if calls["n"] == 1 else self._text_response()

        engine.client.messages.create = _create  # type: ignore[assignment]
        text = await engine._call_with_reliability(
            "some-model", messages=[{"role": "user", "content": "hi"}]
        )
        assert text == "a real position"
        assert calls["n"] == 2
        assert engine._circuit_breaker.failures == 0, (
            "an empty reply must not count as a proxy failure"
        )

    @pytest.mark.asyncio
    async def test_persistent_empty_response_raises(self) -> None:
        """Retries exhausted → EmptyResponseError, so the round records an error."""
        from forge_council.json_utils import EmptyResponseError

        engine = CouncilEngine()
        engine.client = MagicMock()

        async def _create(**kwargs):
            return self._empty_response()

        engine.client.messages.create = _create  # type: ignore[assignment]
        engine.max_retries = 1
        engine.retry_delay = 0.0
        with pytest.raises(EmptyResponseError):
            await engine._call_with_reliability(
                "some-model", messages=[{"role": "user", "content": "hi"}]
            )

    @pytest.mark.asyncio
    async def test_empty_member_response_marks_round_partial(self) -> None:
        """End to end: an empty member reply becomes a recorded error."""
        engine = CouncilEngine()
        engine.client = MagicMock()

        async def _create(**kwargs):
            return self._empty_response()

        engine.client.messages.create = _create  # type: ignore[assignment]
        engine.max_retries = 0
        engine.retry_delay = 0.0
        session = engine.build_session("topic", [AgentRole.ARCHITECT])
        with pytest.raises(RuntimeError):
            # The only member failed, so the round raises rather than silently
            # storing "[empty response]" as its position.
            await engine._round(session, round_number=1)


class TestSeamBudgetDefault:
    """The seam's unspecified ceiling is the member budget, not a magic number.

    It used to default to a hard-coded 4096 that drifted from
    DEFAULT_OUTPUT_BUDGETS["member"]; an unspecified call now resolves the one
    source of truth in config.py.
    """

    @pytest.mark.asyncio
    async def test_unspecified_max_tokens_uses_member_budget(self) -> None:
        from forge_council.config import DEFAULT_OUTPUT_BUDGETS

        engine = CouncilEngine()
        engine.client = MagicMock()
        seen: dict[str, object] = {}

        async def _create(**kwargs):
            seen.update(kwargs)
            block = MagicMock()
            block.text = "ok"
            response = MagicMock()
            response.content = [block]
            response.stop_reason = "end_turn"
            return response

        engine.client.messages.create = _create  # type: ignore[assignment]
        await engine._call_with_reliability(
            "some-model", messages=[{"role": "user", "content": "hi"}]
        )
        assert seen["max_tokens"] == DEFAULT_OUTPUT_BUDGETS["member"]
        assert DEFAULT_OUTPUT_BUDGETS["member"] == 16384


# ─── L1 experience text derivation ───────────────────────────────────────────

class TestExperienceTextDerivation:
    """L1 must record a stance, never the model's planning trailer.

    The 2026-10-24 audit found every experience from the Quant and cc-connect
    reviews had ``position`` = "The user wants my refined perspective…" — the
    thinking block, captured as the first line.  These guard the extraction.
    """

    def test_skips_planning_preamble_and_fences(self) -> None:
        from forge_council.data_quality import derive_experience_text

        response = (
            "The user wants a System Architect review of five items.\n"
            "Let me draft tightly.\n"
            "```markdown\n"
            "## Verdict\n"
            "Split the file at its seams.\n"
            "\n"
            "[FORGE_COUNCIL: response truncated — output budget exhausted mid-sentence]"
        )
        position, reasoning = derive_experience_text(response)
        assert position == "Split the file at its seams."
        assert reasoning == position

    def test_blank_response_yields_empty_text(self) -> None:
        from forge_council.data_quality import derive_experience_text

        assert derive_experience_text("   \n\n") == ("", "")

    def test_single_preamble_line_is_kept_rather_than_dropped(self) -> None:
        from forge_council.data_quality import derive_experience_text

        position, _ = derive_experience_text("Let me think about this.")
        assert position == "Let me think about this."
