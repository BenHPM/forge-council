"""Tests for RoleMemory, Calibration, and Evolution modules."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from click.testing import CliRunner

from forge_council.calibration import Calibrator, calibrate_session
from forge_council.engine import CouncilEngine, ModelTier
from forge_council.evolution import EvolutionEngine, EvolutionReport
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, DiscussionRound, Experience, ModelConfig
from forge_council.store import DiscussionStore


# ─── RoleMemory Tests ─────────────────────────────────────────────────────────

class TestRoleMemory:
    def test_init_creates_db(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        assert memory.db_path.exists()

    def test_record_and_load(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        exp = Experience(
            role=AgentRole.ARCHITECT,
            topic="Microservices debate",
            topic_category="architecture",
            position="Conditional — only if team grows",
            reasoning_summary="Current team size doesn't justify the overhead",
            outcome=None,
            session_id="session123",
        )
        memory.record(exp)

        results = memory.load_for_role(AgentRole.ARCHITECT)
        # Uncalibrated experiences ARE loaded (needed for L1 memory injection)
        assert len(results) == 1
        assert results[0].topic == "Microservices debate"
        assert results[0].outcome is None

    def test_record_calibrated_experience(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        exp = Experience(
            role=AgentRole.DEVELOPER,
            topic="Redis caching",
            topic_category="performance",
            position="Agree — Redis is the right choice",
            outcome="confirmed",
            outcome_notes="Redis deployed, 40% latency reduction",
            session_id="s1",
        )
        exp2 = Experience(
            role=AgentRole.DEVELOPER,
            topic="Kafka migration",
            topic_category="architecture",
            position="Disagree — overkill for current scale",
            outcome="rejected",
            outcome_notes="Team decided to proceed anyway",
            session_id="s2",
        )
        memory.record(exp)
        memory.record(exp2)

        results = memory.load_for_role(AgentRole.DEVELOPER, limit=10)
        assert len(results) == 2
        outcomes = {r.outcome for r in results}
        assert "confirmed" in outcomes
        assert "rejected" in outcomes

    def test_calibrate_updates_outcome(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        exp = Experience(
            role=AgentRole.SECURITY,
            topic="Auth redesign",
            topic_category="security",
            position="Reject — MFA fatigue risk",
            session_id="s1",
        )
        memory.record(exp)

        # Calibrate
        result = memory.calibrate(exp.id, "partial", "MFA was adopted but with session persistence")
        assert result is True

        loaded = memory.load_for_role(AgentRole.SECURITY)
        assert len(loaded) == 1
        assert loaded[0].outcome == "partial"
        assert loaded[0].outcome_notes == "MFA was adopted but with session persistence"
        assert loaded[0].calibrated_at is not None

    def test_calibrate_missing_experience(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        result = memory.calibrate("nonexistent", "confirmed")
        assert result is False

    def test_load_uncalibrated(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        # Add mix of calibrated and uncalibrated
        exp1 = Experience(role=AgentRole.ARCHITECT, topic="T1", position="P1", session_id="s1")
        exp2 = Experience(role=AgentRole.ARCHITECT, topic="T2", position="P2", outcome="confirmed", session_id="s2")
        exp3 = Experience(role=AgentRole.DEVELOPER, topic="T3", position="P3", session_id="s3")
        memory.record(exp1)
        memory.record(exp2)
        memory.record(exp3)

        uncalibrated = memory.load_uncalibrated()
        assert len(uncalibrated) == 2
        topics = {e.topic for e in uncalibrated}
        assert "T1" in topics
        assert "T3" in topics

    def test_stats(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        for i in range(3):
            exp = Experience(
                role=AgentRole.ARCHITECT,
                topic=f"T{i}",
                position=f"P{i}",
                outcome="confirmed" if i < 2 else None,
                session_id=f"s{i}",
            )
            memory.record(exp)

        stats = memory.stats()
        assert stats["total"] == 3
        assert stats["calibrated"] == 2
        assert stats["uncalibrated"] == 1
        assert stats["by_role"]["SystemArchitect"] == 3

    def test_delete_session_removes_only_that_session(self, tmp_path):
        """delete_session removes a session's experiences without touching others."""
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        memory.record(Experience(role=AgentRole.ARCHITECT, topic="T1", position="P1",
                                 session_id="s1"))
        memory.record(Experience(role=AgentRole.DEVELOPER, topic="T2", position="P2",
                                 session_id="s1"))
        memory.record(Experience(role=AgentRole.ARCHITECT, topic="T3", position="P3",
                                 session_id="s2"))
        removed = memory.delete_session("s1")
        assert removed == 2
        assert memory.count_sessions() == 1
        remaining = memory.load_for_role(AgentRole.ARCHITECT)
        assert len(remaining) == 1
        assert remaining[0].session_id == "s2"

    def test_delete_session_missing_is_noop(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        assert memory.delete_session("nonexistent") == 0

    def test_delete_removes_only_that_experience(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        keep = Experience(role=AgentRole.ARCHITECT, topic="keep",
                          position="Keep me", session_id="s")
        drop = Experience(role=AgentRole.DEVELOPER, topic="drop",
                          position="Let me draft", session_id="s")
        memory.record(keep)
        memory.record(drop)

        assert memory.delete(drop.id) is True
        assert [r["id"] for r in memory.all_records()] == [keep.id]
        assert memory.delete(drop.id) is False

    def test_count_sessions_distinct(self, tmp_path):
        """count_sessions counts distinct discussions, not experiences."""
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        # 4 experiences spread over 3 distinct sessions
        for i in range(3):
            memory.record(Experience(role=AgentRole.ARCHITECT, topic=f"T{i}",
                                     position=f"P{i}", session_id=f"s{i}"))
        memory.record(Experience(role=AgentRole.DEVELOPER, topic="T4",
                                 position="P4", session_id="s0"))
        assert memory.count_sessions() == 3

    def test_count_sessions_by_project(self, tmp_path):
        """count_sessions with project_name filters to that project."""
        memory = RoleMemory(db_path=tmp_path / "memory.db")
        memory.record(Experience(role=AgentRole.ARCHITECT, topic="T1", position="P1",
                                 session_id="s1"), project_name="quant")
        memory.record(Experience(role=AgentRole.ARCHITECT, topic="T2", position="P2",
                                 session_id="s2"), project_name="quant")
        memory.record(Experience(role=AgentRole.ARCHITECT, topic="T3", position="P3",
                                 session_id="s3"), project_name="idiom")
        assert memory.count_sessions() == 3
        assert memory.count_sessions(project_name="quant") == 2

    def test_memory_context_injection(self, tmp_path):
        """Engine should inject memory context into system prompt."""
        memory = RoleMemory(db_path=tmp_path / "memory.db")

        # Pre-populate a calibrated experience
        exp = Experience(
            role=AgentRole.ARCHITECT,
            topic="Microservices debate",
            position="Conditional — only with team growth",
            outcome="confirmed",
            outcome_notes="Team grew to 8 engineers, microservices were adopted",
            session_id="s1",
        )
        memory.record(exp)
        memory.calibrate(exp.id, "confirmed", exp.outcome_notes)

        engine = CouncilEngine(memory=memory, memory_limit=2)
        member = engine.create_member(AgentRole.ARCHITECT)

        prompt = member.system_prompt
        assert "Past Evaluations" in prompt
        assert "Microservices debate" in prompt
        assert "Adopted" in prompt

    def test_memory_none_does_not_crash(self, tmp_path):
        """Engine with memory=None should work normally."""
        engine = CouncilEngine(memory=None)
        member = engine.create_member(AgentRole.DEVELOPER)
        assert "Past Evaluations" not in member.system_prompt


class TestL1ProjectTagging:
    """L1 experiences must be tagged with the project whose store holds the
    session — not the CWD's auto-detected name (documents/hos-ralph split)."""

    def test_record_experiences_uses_engine_project_name(self, tmp_path):
        memory = RoleMemory(db_path=tmp_path / "growth.db")
        engine = CouncilEngine(memory=memory, project_name="hos-ralph")
        session = engine.build_session("tier topic", [AgentRole.DEVELOPER, AgentRole.ARCHITECT])
        round_ = DiscussionRound(
            round_number=1,
            responses={m.id: "Approve\nReasoning follows here." for m in session.members},
        )
        session.rounds.append(round_)

        engine._record_experiences(session)

        rows = memory.load_uncalibrated()
        assert len(rows) == 2
        # The tag round-trips: resolve_data_dir(project_name=tag) is the store dir
        from forge_council.data_dir import resolve_data_dir
        for exp in rows:
            assert exp.project_name == "hos-ralph"

    def test_record_experiences_falls_back_to_detection(self, tmp_path):
        """Legacy/library callers without project_name keep auto-detection."""
        memory = RoleMemory(db_path=tmp_path / "growth.db")
        engine = CouncilEngine(memory=memory, project_name=None)
        session = engine.build_session("tier topic", [AgentRole.DEVELOPER])
        round_ = DiscussionRound(round_number=1, responses={session.members[0].id: "Ok\nwhy"})
        session.rounds.append(round_)

        engine._record_experiences(session)

        rows = memory.load_uncalibrated()
        assert len(rows) == 1
        from forge_council.data_dir import detect_project_name
        assert rows[0].project_name == detect_project_name()

    def test_cli_engine_gets_resolved_project_name(self, tmp_path):
        """_make_engine passes the resolved data dir's name — the same place
        the session will be persisted."""
        from forge_council import cli
        with patch("forge_council.cli.resolve_data_dir") as mock_resolve, \
             patch("forge_council.cli.RoleMemory") as MockMemory, \
             patch("forge_council.cli.CouncilEngine") as MockEngine, \
             patch("forge_council.cli.get_defaults", return_value={"memory_limit": 3}), \
             patch("forge_council.cli.get_proxy_url", return_value="http://x"):
            mock_resolve.return_value = Path("C:/fake/projects/hos-ralph")
            cli._make_engine()
        assert MockEngine.call_args[1]["project_name"] == "hos-ralph"

    def test_explicit_data_dir_tag_matches_store_end_to_end(self, tmp_path):
        """The invariant that failed for HOS-Ralph 2026-09-08: the L1 tag must
        equal the project dir the session actually lands in.  Uses the REAL
        resolve_data_dir (no mock) — the production failure happened precisely
        because the store resolved via explicit --data-dir while experience
        tagging auto-detected from a different CWD ('documents')."""
        from forge_council import cli
        store_dir = tmp_path / "projects" / "hos-ralph"
        store_dir.mkdir(parents=True)
        with patch("forge_council.cli.RoleMemory"), \
             patch("forge_council.cli.get_defaults", return_value={"memory_limit": 3}), \
             patch("forge_council.cli.get_proxy_url", return_value="http://x"):
            engine, _ = cli._make_engine(data_dir=str(store_dir))
        assert engine.project_name == "hos-ralph"


# ─── Calibration Tests ────────────────────────────────────────────────────────

class TestCalibrator:
    @pytest.mark.asyncio
    async def test_calibrate_session_not_found(self):
        store = MagicMock()
        store.load.return_value = None

        result = await calibrate_session("nonexistent", store=store)
        assert "error" in result

    @pytest.mark.asyncio
    async def test_calibrate_no_experiences(self, tmp_path):
        """Calibration should handle sessions with no recorded experiences."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")

        session = store.list_recent(limit=1)  # empty
        calibrator = Calibrator()

        # Create a mock session with no experiences
        mock_session = MagicMock()
        mock_session.id = "test123"
        mock_session.synthesis = "Test outcome"

        result = await calibrator.calibrate_session(mock_session, memory)
        assert "note" in result


# ─── Evolution Tests ──────────────────────────────────────────────────────────

class TestEvolution:
    def test_evolution_report_init(self):
        report = EvolutionReport(AgentRole.ARCHITECT)
        assert report.role == AgentRole.ARCHITECT
        assert report.blinders == []
        assert report.confidence == "medium"

    def test_evolution_report_to_dict(self):
        report = EvolutionReport(AgentRole.SECURITY)
        report.blinders = ["Over-weights compliance over usability"]
        report.biases = ["Pessimism bias"]
        report.suggested_perspective_additions = ["Consider usability trade-offs"]
        report.confidence = "high"
        report.summary = "Security consistently misses usability concerns."

        d = report.to_dict()
        assert d["role"] == "SecurityArchitect"
        assert len(d["blinders"]) == 1
        assert d["confidence"] == "high"

        # Should be JSON-serializable
        json.dumps(d)

    @pytest.mark.asyncio
    async def test_evolve_insufficient_data(self, tmp_path):
        """Should return None when fewer than min_calibrations."""
        memory = RoleMemory(db_path=tmp_path / "test.db")
        engine = CouncilEngine()
        evo = EvolutionEngine()

        # No data
        result = await evo.evolve_role(AgentRole.ARCHITECT, memory, engine, min_calibrations=5)
        assert result is None

        # Add only 3 calibrated experiences (below threshold)
        for i in range(3):
            exp = Experience(
                role=AgentRole.ARCHITECT,
                topic=f"T{i}",
                position=f"P{i}",
                outcome="confirmed",
                session_id=f"s{i}",
            )
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")

        result = await evo.evolve_role(AgentRole.ARCHITECT, memory, engine, min_calibrations=5)
        assert result is None

    @pytest.mark.asyncio
    async def test_evolve_with_sufficient_data(self, tmp_path):
        """Should return a report when enough calibrations exist."""
        memory = RoleMemory(db_path=tmp_path / "test.db")
        engine = CouncilEngine()
        evo = EvolutionEngine()

        # Add 6 calibrated experiences (above threshold of 5)
        for i in range(6):
            exp = Experience(
                role=AgentRole.REVIEWER,
                topic=f"Review topic {i}",
                position=f"Rejected due to flaw {i}",
                reasoning_summary=f"The proposal had critical flaw {i}",
                outcome="rejected" if i < 3 else "confirmed",
                outcome_notes=f"Outcome notes {i}",
                session_id=f"s{i}",
            )
            memory.record(exp)
            memory.calibrate(exp.id, exp.outcome or "unknown", exp.outcome_notes)

        # Mock the API call
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text=json.dumps({
            "blinders": ["Focuses too much on edge cases"],
            "biases": ["Negativity bias"],
            "suggested_perspective_additions": ["Balance criticism with constructive alternatives"],
            "suggested_framework_changes": ["Add 'constructive alternatives' dimension"],
            "confidence": "medium",
            "summary": "The Opponent tends to reject proposals without offering alternatives."
        }))]

        async def mock_create(*args, **kwargs):
            return mock_response

        with patch.object(evo.client.messages, "create", side_effect=mock_create):
            result = await evo.evolve_role(
                AgentRole.REVIEWER, memory, engine, min_calibrations=5
            )

        assert result is not None
        assert len(result.blinders) == 1
        assert result.confidence == "medium"
