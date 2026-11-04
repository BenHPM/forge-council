"""Regression tests for the 2026-11-04 growth-loop hardening.

One test per failure class the audit now detects, so the next regression is
caught by the suite instead of by producing another week of polluted data.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from click.testing import CliRunner

from forge_council import cli as cli_module
from forge_council.calibration import Calibrator
from forge_council.config import DEFAULT_OUTPUT_BUDGETS
from forge_council.data_quality import (
    classify_verdict,
    derive_experience_text,
    looks_like_heading_position,
    looks_like_test_topic,
    looks_like_thinking,
)
from forge_council.engine import CouncilEngine
from forge_council.evolution import (
    MAX_PERSPECTIVE_CHARS,
    MAX_PROMPT_CHARS,
    EvolutionEngine,
    EvolutionWriter,
)
from forge_council.memory import RoleMemory
from forge_council.models import (
    AgentRole,
    DiscussionRound,
    DiscussionSession,
    Experience,
    MetaReview,
)
from forge_council.roles import ROLE_PERSPECTIVES
from forge_council.store import DiscussionStore


# ─── L1 extraction: headings are structure, not stances ──────────────────────

class TestHeadingAwareExtraction:
    @pytest.mark.parametrize("response, expected", [
        (
            "## Scope Guard\n**Decision question:** which dimensions are systemically "
            "broken and in what order?\nMore detail.",
            "Decision question",
        ),
        (
            "## 核心决策问题与范围界定\n**决策问题：** 在「不加新策略」的约束下，方案 A 是否具备证据？\n范围内。",
            "决策问题",
        ),
        (
            "## 决策（一句话先行）\n**Approve-with-conditions**：把台账定为唯一深挖维度。\n理由。",
            "Approve-with-conditions",
        ),
        (
            "## 1. Substantive Position（先给出可被证伪的领域断言）\n"
            "**断言（可证伪）：方案A的择时 alpha 在统计上不可识别。**\n机制。",
            "断言",
        ),
        (
            "## Operational Risks\nFirst real sentence that states the stance.\nBecause.",
            "First real sentence",
        ),
    ])
    def test_heading_is_skipped_for_the_following_stance(self, response, expected):
        position, _ = derive_experience_text(response)
        assert expected in position
        assert not looks_like_heading_position(position)

    def test_verdict_heading_with_content_is_kept(self):
        position, _ = derive_experience_text(
            "## Verdict: Reject — the fix is a symptom patch.\nReasoning."
        )
        assert position.startswith("Verdict: Reject")
        assert not looks_like_heading_position(position)

    def test_thinking_lines_are_not_carried_into_reasoning(self):
        position, reasoning = derive_experience_text(
            "**Approve with conditions.**\n"
            "Then table. Then: Steelman first? I'll compress.\n"
            "The condition is a rollback path."
        )
        assert position.startswith("Approve with conditions.")
        assert "Steelman" not in reasoning
        assert "rollback path" in reasoning

    def test_position_cap_prefers_a_sentence_boundary(self):
        text = "**Approve with conditions.** " + ("This supporting clause is long. " * 30)
        position, _ = derive_experience_text(text)
        assert len(position) <= 400
        assert "Approve with conditions." in position
        assert position.endswith("long.")


class TestTextDetectors:
    def test_heading_detector(self):
        assert looks_like_heading_position("## Scope Guard")
        assert looks_like_heading_position("### 1. Position")
        assert not looks_like_heading_position("Verdict: reject")

    def test_thinking_detector_does_not_flag_a_stance(self):
        assert looks_like_thinking("Then table. Then: Steelman first?")
        assert looks_like_thinking("Let me draft tightly.")
        assert not looks_like_thinking("I am not moving off the Round 2 position.")

    def test_test_topic_detector_is_bilingual_and_precise(self):
        assert looks_like_test_topic("Smoke test: should we cache the loader?")
        assert looks_like_test_topic("smoke2")
        assert looks_like_test_topic("marker-check")
        assert looks_like_test_topic("测试话题：渲染")
        assert not looks_like_test_topic("testability review of the parser")
        assert not looks_like_test_topic("Strongest argument for the design")
        # A long real topic may quote "tests"/"测试" in injected context.
        assert not looks_like_test_topic("专项深审：" + ("背景包含测试污染 " * 30))
        assert not looks_like_test_topic("HOS-Ralph 架构评审：152 条测试全部通过")

    def test_experience_topic_drops_injected_context(self):
        from forge_council.data_quality import experience_topic
        topic = (
            "专项深审：D2 校验器语义 + D4 测试保真\n\n"
            "## 上下文（由调用方注入）\n# 背景\n上一轮 5 专家维度扫描结论..."
        )
        assert experience_topic(topic) == "专项深审：D2 校验器语义 + D4 测试保真"


# ─── Verdict classification: partial is not rejection ────────────────────────

class TestVerdictClassification:
    def test_conditional_and_framing_are_not_rejections(self):
        assert classify_verdict("**Blocking on one point only:** the fix is a patch.") == "partial"
        assert classify_verdict("I do not accept TheOpponent's framing.") == ""
        assert classify_verdict("Non-blocking on the frame, blocking on one rank.") == "partial"

    def test_explicit_rejections_are_detected(self):
        assert classify_verdict("**Reject — the plan is unsafe.**") == "reject"
        assert classify_verdict("**拒绝：证据不足。**") == "reject"


# ─── Meta-review: an all-empty object is not a successful review ─────────────

class TestEmptyMetaReviewIsNotSuccess:
    @staticmethod
    def _session(engine: CouncilEngine) -> DiscussionSession:
        session = engine.build_session("topic", [AgentRole.ARCHITECT])
        member_id = session.members[0].id
        session.rounds.append(
            DiscussionRound(round_number=1, responses={member_id: "A response."})
        )
        session.synthesis = "A synthesis."
        return session

    @pytest.mark.asyncio
    async def test_empty_object_falls_back_to_the_diagnostic_error(self):
        engine = CouncilEngine()
        engine.client = MagicMock()

        async def _empty_create(**kwargs):
            block = MagicMock()
            block.text = "{}"
            response = MagicMock()
            response.content = [block]
            return response

        engine.client.messages.create = _empty_create
        engine.max_retries = 0
        engine.retry_delay = 0.0

        mr = await engine._meta_review(self._session(engine))
        assert mr.raw_response.startswith("META_REVIEW_ERROR:")
        assert any("self-check failed" in s for s in mr.next_review_suggestions)

    def test_parser_rejects_the_empty_object(self):
        engine = CouncilEngine()
        assert engine._parse_meta_review_response("{}") is None

    def test_parser_accepts_real_content(self):
        engine = CouncilEngine()
        parsed = engine._parse_meta_review_response(json.dumps({
            "covered_dimensions": [
                {"name": "security", "display_name": "Security",
                 "covered_by": ["SystemArchitect"]}
            ],
            "skipped_dimensions": [],
            "unintentional_gaps": [],
            "next_review_suggestions": [],
            "gut_feelings": [],
        }))
        assert parsed is not None
        assert parsed.covered_dimensions[0].name == "security"


# ─── Contradiction signal precision ──────────────────────────────────────────

class TestContradictionSignal:
    @staticmethod
    def _signals(response: str) -> list:
        engine = CouncilEngine()
        session = engine.build_session("topic", [AgentRole.REVIEWER, AgentRole.DEVELOPER])
        session.meta_review = MetaReview()
        session.rounds.append(DiscussionRound(
            round_number=1,
            responses={
                session.members[0].id: response,
                session.members[1].id: "Approve with conditions.",
            },
        ))
        session.synthesis = "The council recommends proceeding with the plan."
        return engine._detect_signals_intra_session(session)

    def test_partial_blocking_does_not_fire(self):
        signals = self._signals("**Blocking on one point only:** the fix is a patch.")
        assert not [s for s in signals if s.signal_type == "contradiction"]

    def test_explicit_rejection_fires(self):
        signals = self._signals("**Reject — the plan is unsafe.**")
        assert [s for s in signals if s.signal_type == "contradiction"]


# ─── Output ceilings ─────────────────────────────────────────────────────────

def test_output_budgets_are_no_longer_binding():
    assert DEFAULT_OUTPUT_BUDGETS["member"] == 16384
    assert DEFAULT_OUTPUT_BUDGETS["summary"] == 4096


# ─── Real-world outcome (L2 ground truth) ────────────────────────────────────

class TestActualOutcome:
    def test_store_round_trip(self, tmp_path: Path):
        store = DiscussionStore(db_path=tmp_path / "proj" / "forge_council.db")
        session = DiscussionSession(topic="t", members=[], synthesis="s")
        store.save(session)
        assert store.set_actual_outcome(session.id, "The rollout failed in staging.") is True
        assert store.load(session.id).actual_outcome == "The rollout failed in staging."
        assert store.set_actual_outcome("missing", "x") is False

    def test_calibration_uses_the_actual_outcome_when_present(self):
        session = DiscussionSession(topic="t", members=[], synthesis="council says yes")
        label, text = Calibrator._outcome_evidence(session)
        assert "NOT independent ground truth" in label
        assert text == "council says yes"

        session.actual_outcome = "The feature shipped and broke production."
        label, text = Calibrator._outcome_evidence(session)
        assert "Actual real-world outcome" in label
        assert text == "The feature shipped and broke production."

    def test_outcome_cli_writes_to_the_project_store(self, tmp_path: Path):
        data_dir = tmp_path / "projects" / "proj"
        store = DiscussionStore(db_path=data_dir / "forge_council.db")
        session = DiscussionSession(topic="t", members=[], synthesis="s")
        store.save(session)

        runner = CliRunner()
        result = runner.invoke(cli_module.cli, [
            "outcome", "-s", session.id, "--result", "it worked",
            "--data-dir", str(data_dir),
        ])
        assert result.exit_code == 0, result.output
        assert store.load(session.id).actual_outcome == "it worked"

        missing = runner.invoke(cli_module.cli, [
            "outcome", "-s", "nope", "--result", "x", "--data-dir", str(data_dir),
        ])
        assert missing.exit_code == 1

    def test_outcome_resets_a_synthesis_based_calibration(self, tmp_path: Path):
        """A later real outcome must supersede an earlier synthesis judgement."""
        data_dir = tmp_path / "projects" / "proj"
        store = DiscussionStore(db_path=data_dir / "forge_council.db")
        session = DiscussionSession(topic="t", members=[], synthesis="s")
        store.save(session)

        memory = RoleMemory()
        exp = Experience(
            role=AgentRole.ARCHITECT, topic="t", position="Approve.",
            session_id=session.id,
        )
        memory.record(exp, project_name="proj")
        memory.calibrate(exp.id, "confirmed", "judged against the synthesis")

        runner = CliRunner()
        result = runner.invoke(cli_module.cli, [
            "outcome", "-s", session.id, "--result", "it failed in production",
            "--data-dir", str(data_dir),
        ])
        assert result.exit_code == 0, result.output
        row = next(r for r in memory.all_records() if r["id"] == exp.id)
        assert row["outcome"] is None
        assert row["calibrated_at"] is None


# ─── Audit: detect and repair heading positions from stored responses ────────

class TestAuditRepairsHeadingPositions:
    def test_dry_run_detects_and_repair_rewrites(self, tmp_path: Path, monkeypatch):
        from forge_council import data_dir as data_dir_module

        projects_root = tmp_path / "projects"
        proj_dir = projects_root / "proj"
        proj_dir.mkdir(parents=True)
        engine = CouncilEngine()
        session = engine.build_session("topic", [AgentRole.REVIEWER])
        member_id = session.members[0].id
        session.rounds.append(DiscussionRound(
            round_number=1,
            responses={member_id: (
                "## Scope Guard\n**Decision question:** which dimensions are broken "
                "and in what order should they be attacked?\nMore detail."
            )},
        ))
        session.synthesis = "synthesis"
        DiscussionStore(db_path=proj_dir / "forge_council.db").save(session)

        memory = RoleMemory()
        exp = Experience(
            role=AgentRole.REVIEWER,
            topic="topic",
            position="## Scope Guard",
            reasoning_summary="old reasoning",
            session_id=session.id,
        )
        memory.record(exp, project_name="proj")
        memory.calibrate(exp.id, "confirmed", "judged against the heading")

        monkeypatch.setattr(data_dir_module, "DEFAULT_DATA_ROOT", projects_root)

        runner = CliRunner()
        dry = runner.invoke(cli_module.cli, ["audit", "--json"])
        assert dry.exit_code == 0, dry.output
        payload = json.loads(dry.output)
        assert payload["experiences"]["heading_positions"] >= 1

        repaired = runner.invoke(cli_module.cli, ["audit", "--repair", "--json"])
        assert repaired.exit_code == 0, repaired.output
        row = next(r for r in memory.all_records() if r["id"] == exp.id)
        assert not looks_like_heading_position(row["position"])
        assert "Decision question" in row["position"]
        # The old outcome judged a heading, so it must be reset.
        assert row["outcome"] is None
        assert row["calibrated_at"] is None


# ─── Audit JSON must survive long topics (Rich wrapping regression) ─────────

def test_audit_json_is_parseable_with_long_topics(tmp_path: Path, monkeypatch):
    from forge_council import data_dir as data_dir_module

    projects_root = tmp_path / "projects"
    proj_dir = projects_root / "proj"
    proj_dir.mkdir(parents=True)
    long_topic = "评审一个很长的上下文话题：" + ("细节 " * 80)
    store = DiscussionStore(db_path=proj_dir / "forge_council.db")
    store.save(DiscussionSession(
        topic=long_topic, members=[], synthesis="s",
        completion="partial", partial_reasons=["truncated"],
    ))

    monkeypatch.setattr(data_dir_module, "DEFAULT_DATA_ROOT", projects_root)
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, ["audit", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)  # would fail if Rich wrapped a JSON string
    assert payload["degraded_sessions"][0]["topic"] == long_topic


# ─── dimensions --signals: unintentional gaps are first-class signals ───────

def test_dimensions_signals_include_unintentional_gaps(tmp_path: Path, monkeypatch):
    from forge_council import data_dir as data_dir_module

    projects_root = tmp_path / "projects"
    proj_dir = projects_root / "proj"
    proj_dir.mkdir(parents=True)
    store = DiscussionStore(db_path=proj_dir / "forge_council.db")
    store.save(DiscussionSession(
        topic="t", members=[], synthesis="s",
        meta_review=MetaReview(unintentional_gaps=["data_flow", "observability"]),
    ))

    monkeypatch.setattr(data_dir_module, "DEFAULT_DATA_ROOT", projects_root)
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, ["dimensions", "--signals", "--all-projects", "--json"])
    assert result.exit_code == 0, result.output
    signals = json.loads(result.output)
    gaps = {s["description"] for s in signals if s["signal_type"] == "unintentional_gap"}
    assert {"data_flow", "observability"} <= gaps


# ─── L3: full perspective + paraphrase dedup + bounded consolidation ────────

class TestEvolutionHardening:
    @staticmethod
    def _memory_with_calibrations(tmp_path: Path, role: AgentRole) -> RoleMemory:
        memory = RoleMemory(db_path=tmp_path / "growth.db")
        for i in range(5):
            exp = Experience(
                role=role, topic=f"topic {i}", position="Approve with conditions.",
                session_id=f"session-{i}",
            )
            exp.outcome = "confirmed"
            exp.calibrated_at = datetime.now()
            memory.record(exp, project_name="proj")
        return memory

    def test_evolution_prompt_sees_the_full_perspective(self, tmp_path: Path):
        captured: dict[str, str] = {}

        async def fake_create(**kwargs):
            captured["prompt"] = kwargs["messages"][0]["content"]
            block = MagicMock()
            block.text = json.dumps({
                "blinders": [], "biases": [], "suggested_perspective_additions": [],
                "suggested_framework_changes": [], "confidence": "medium", "summary": "s",
            })
            response = MagicMock()
            response.content = [block]
            return response

        client = MagicMock()
        client.messages = MagicMock()
        client.messages.create = fake_create
        engine = EvolutionEngine(client=client, model="test-model")
        memory = self._memory_with_calibrations(tmp_path, AgentRole.ARCHITECT)

        asyncio.run(engine.evolve_role(
            AgentRole.ARCHITECT, memory, MagicMock(), min_calibrations=5,
        ))
        tail = ROLE_PERSPECTIVES[AgentRole.ARCHITECT][-120:]
        assert tail in captured["prompt"]
        from forge_council.roles import ROLE_PROMPTS
        assert ROLE_PROMPTS[AgentRole.ARCHITECT][-120:] in captured["prompt"]

    @staticmethod
    def _no_call_engine() -> EvolutionEngine:
        class _NoCall:
            async def create(self, **kwargs):  # pragma: no cover - must not run
                raise AssertionError("consolidation must be deterministic")

        client = MagicMock()
        client.messages = MagicMock()
        client.messages.create = _NoCall().create
        return EvolutionEngine(client=client, model="test-model")

    def test_consolidation_bounds_a_bloated_perspective_without_a_model(self):
        engine = self._no_call_engine()
        original = " ".join(
            f"Rule {i} about metric{i} and owner{i}." for i in range(300)
        )
        out = asyncio.run(engine.consolidate_perspective(
            AgentRole.ARCHITECT, original, limit=MAX_PERSPECTIVE_CHARS,
        ))
        assert len(out) <= MAX_PERSPECTIVE_CHARS
        assert out != original
        assert "rules omitted" in out

    def test_consolidation_preserves_the_placeholder_at_the_end(self):
        engine = self._no_call_engine()
        original = "\n".join(
            f"Rule {i}: add a mandatory output schema variant {i}." for i in range(200)
        ) + "\n{perspective}"
        out = asyncio.run(engine.consolidate_prompt(
            AgentRole.ARCHITECT, original, limit=MAX_PROMPT_CHARS,
        ))
        assert out.count("{perspective}") == 1
        assert len(out) <= MAX_PROMPT_CHARS
        assert out.rstrip().endswith("{perspective}")

    def test_consolidation_refuses_a_prompt_without_exactly_one_placeholder(self):
        engine = self._no_call_engine()
        for original in ("x" * 4000, ("x" * 4000) + "{perspective}{perspective}"):
            out = asyncio.run(engine.consolidate_prompt(
                AgentRole.ARCHITECT, original, limit=MAX_PROMPT_CHARS,
            ))
            assert out == original

    def test_consolidation_preserves_the_base_output_contract(self):
        """Only appended rules may be trimmed; the base prompt stays verbatim."""
        import yaml as _yaml
        baseline = _yaml.safe_load(
            (Path(__file__).resolve().parents[1] / "forge_council" / "roles_data.yaml")
            .read_text(encoding="utf-8")
        )
        base = baseline["ROLE_PROMPTS"]["SystemArchitect"]
        base_head, _, base_tail = base.partition("{perspective}")
        original = (
            base_head
            + "\n".join(f"Add rule variant {i}: enforce invariant {i}." for i in range(200))
            + "{perspective}"
            + base_tail
        )
        engine = self._no_call_engine()
        out = asyncio.run(engine.consolidate_prompt(
            AgentRole.ARCHITECT, original, limit=MAX_PROMPT_CHARS,
        ))
        assert out.startswith(base_head)
        assert out.split("{perspective}", 1)[1] == base_tail
        assert out.count("{perspective}") == 1
        assert len(out) <= MAX_PROMPT_CHARS

    def test_set_perspective_round_trip(self, tmp_path: Path):
        path = tmp_path / "role_overrides.yaml"
        writer = EvolutionWriter(data_file=path)
        writer.set_perspective(AgentRole.ARCHITECT, "Short, merged perspective.")
        assert writer.get_perspective(AgentRole.ARCHITECT) == "Short, merged perspective."

    def test_auto_evolve_apply_with_no_qualifying_roles(self, tmp_path: Path):
        """The post-loop consolidation must not reference an undefined writer."""
        runner = CliRunner()
        result = runner.invoke(cli_module.cli, [
            "evolve", "--auto", "--apply", "--data-dir", str(tmp_path / "data"),
        ])
        assert result.exit_code == 0, result.output
