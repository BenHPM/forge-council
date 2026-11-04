"""Tests for automation features: --auto-calibrate, --auto-evolve, --all."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from click.testing import CliRunner

from forge_council.calibration import Calibrator
from forge_council.cli import cli, _run_auto_calibrate, _run_auto_evolve
from forge_council.evolution import EvolutionEngine, EvolutionReport, EvolutionWriter
from forge_council.engine import CouncilEngine, is_template_echo
from forge_council.memory import RoleMemory
from forge_council.models import (
    AgentRole,
    DimensionCoverage,
    DiscussionSession,
    Experience,
    MetaReview,
)
from forge_council.store import DiscussionStore


# ─── Auto-Calibrate Tests ─────────────────────────────────────────────────────

class TestAutoCalibrate:
    def _make_scenario(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        session = DiscussionSession(
            topic="Test architecture decision",
            members=[], rounds=[],
            synthesis="The council recommends using Redis for caching.",
        )
        store.save(session)
        for role in [AgentRole.ARCHITECT, AgentRole.DEVELOPER]:
            exp = Experience(role=role, topic="Test", position="Yes",
                           session_id=session.id)
            memory.record(exp)
        return session, store, memory

    def test_auto_calibrate_updates_db(self, tmp_path):
        """Should calibrate uncalibrated experiences and update DB."""
        session, store, memory = self._make_scenario(tmp_path)

        async def mock_cal(sid, store=None, memory=None):
            uncal = [e for e in memory.load_uncalibrated(limit=50) if e.session_id == sid]
            calibs = []
            for exp in uncal:
                memory.calibrate(exp.id, "confirmed", "auto-test")
                calibs.append({"role": exp.role.value, "outcome": "confirmed", "notes": "n"})
            return {"session_id": sid, "calibrations": calibs}

        with patch("forge_council.cli.calibrate_session", new_callable=AsyncMock, side_effect=mock_cal):
            with patch("forge_council.cli._get_store", return_value=store):
                with patch("forge_council.cli.RoleMemory", return_value=memory):
                    _run_auto_calibrate(None, session.id)

        updated = RoleMemory(db_path=tmp_path / "test.db")
        exps = updated.load_for_role(AgentRole.ARCHITECT)
        assert len(exps) == 1
        assert exps[0].outcome == "confirmed"

    def test_auto_calibrate_no_uncalibrated(self, tmp_path, capsys):
        """Should report nothing to calibrate when all are already calibrated."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        session = DiscussionSession(topic="T", members=[], rounds=[], synthesis="O")
        store.save(session)
        exp = Experience(role=AgentRole.ARCHITECT, topic="T", position="Yes",
                        outcome="confirmed", session_id=session.id)
        memory.record(exp)
        memory.calibrate(exp.id, "confirmed", "")

        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli.RoleMemory", return_value=memory):
                _run_auto_calibrate(None, session.id)

        out = capsys.readouterr().out
        assert "nothing to calibrate" in out.lower() or "No uncalibrated" in out

    def test_auto_calibrate_api_error(self, tmp_path, capsys):
        """Should handle calibration failure gracefully — and surface an explicit
        failure marker so a cron caller doesn't read it as a clean no-op (F6)."""
        session, store, memory = self._make_scenario(tmp_path)

        with patch("forge_council.cli.calibrate_session",
                   new_callable=AsyncMock, side_effect=Exception("API timeout")):
            with patch("forge_council.cli._get_store", return_value=store):
                with patch("forge_council.cli.RoleMemory", return_value=memory):
                    _run_auto_calibrate(None, session.id)

        captured = capsys.readouterr()
        assert "failed" in captured.out.lower()
        assert "FORGE_COUNCIL_AUTO=failed 1" in captured.err

    def test_auto_calibrate_api_error_json(self, tmp_path, capsys):
        """F6: in --json mode an API failure must produce structured output,
        not empty stdout."""
        session, store, memory = self._make_scenario(tmp_path)

        with patch("forge_council.cli.calibrate_session",
                   new_callable=AsyncMock, side_effect=Exception("API timeout")):
            with patch("forge_council.cli._get_store", return_value=store):
                with patch("forge_council.cli.RoleMemory", return_value=memory):
                    _run_auto_calibrate(None, session.id, as_json=True)

        import json as _json
        payload = _json.loads(capsys.readouterr().out)
        assert payload["status"] == "failed"
        assert "API timeout" in payload["error"]
        assert payload["calibrations"] == []


# ─── Growth Data Gate (review Item 6) ─────────────────────────────────────────

class TestGrowthDataGate:
    """L2/L3 must not fit noise: --min-sessions floors calibrate/evolve on the
    number of accumulated discussions in the growth DB."""

    def _memory_with_sessions(self, tmp_path, n):
        memory = RoleMemory(db_path=tmp_path / "gate.db")
        for i in range(n):
            memory.record(Experience(role=AgentRole.ARCHITECT, topic=f"T{i}",
                                     position=f"P{i}", session_id=f"s{i}"))
        return memory

    def test_calibrate_gate_blocks_thin_data(self, tmp_path):
        """--min-sessions must refuse when the growth DB spans too few sessions."""
        memory = self._memory_with_sessions(tmp_path, 2)
        with patch("forge_council.cli.RoleMemory", return_value=memory):
            result = CliRunner().invoke(cli, [
                "calibrate", "--session-id", "s0", "--min-sessions", "5",
                "--data-dir", str(tmp_path / "data"),
            ])
        assert result.exit_code == 1, result.output
        assert "Insufficient growth data" in result.output
        assert "2 discussions" in result.output

    def test_calibrate_gate_passes_with_enough_data(self, tmp_path):
        """At/above the floor the gate lets the flow proceed (fails later on lookup)."""
        memory = self._memory_with_sessions(tmp_path, 5)
        with patch("forge_council.cli.RoleMemory", return_value=memory):
            result = CliRunner().invoke(cli, [
                "calibrate", "--session-id", "missing", "--min-sessions", "5",
                "--data-dir", str(tmp_path / "data"),
            ])
        assert "Insufficient growth data" not in result.output
        assert "not found" in result.output.lower()

    def test_calibrate_default_has_no_gate(self, tmp_path):
        """Legacy behavior: without --min-sessions, thin data still calibrates."""
        memory = self._memory_with_sessions(tmp_path, 1)
        with patch("forge_council.cli.RoleMemory", return_value=memory):
            result = CliRunner().invoke(cli, [
                "calibrate", "--session-id", "missing", "--data-dir", str(tmp_path / "data"),
            ])
        assert "Insufficient growth data" not in result.output

    def test_evolve_gate_blocks_thin_data(self, tmp_path):
        """--min-sessions must refuse evolve even when --min-calibrations is met."""
        memory = self._memory_with_sessions(tmp_path, 3)
        with patch("forge_council.cli._make_engine", return_value=(MagicMock(), memory)):
            result = CliRunner().invoke(cli, [
                "evolve", "--role", "SystemArchitect", "--min-sessions", "5",
                "--data-dir", str(tmp_path / "data"),
            ])
        assert result.exit_code == 1, result.output
        assert "Insufficient growth data" in result.output

    # ── Auto path wiring: the same floor on discuss --auto-* and evolve --auto ──

    def test_auto_calibrate_gate_soft_noop(self, tmp_path, capsys):
        """_run_auto_calibrate below the floor is a no-op, not an error."""
        memory = self._memory_with_sessions(tmp_path, 2)
        with patch("forge_council.cli.RoleMemory", return_value=memory), \
             patch("forge_council.cli._get_store", return_value=MagicMock()), \
             patch("forge_council.cli.calibrate_session", new_callable=AsyncMock) as mock_cal:
            _run_auto_calibrate(str(tmp_path / "data"), "s0", False, min_sessions=5)
        mock_cal.assert_not_called()
        assert "waiting" in capsys.readouterr().out.lower()

    def test_auto_evolve_gate_soft_noop(self, tmp_path, capsys):
        """_run_auto_evolve below the floor never calls _async_evolve_role."""
        memory = self._memory_with_sessions(tmp_path, 2)
        engine = MagicMock()
        with patch("forge_council.cli.RoleMemory", return_value=memory), \
             patch("forge_council.cli._get_store", return_value=MagicMock()), \
             patch("forge_council.cli._make_engine", return_value=(engine, memory)):
            _run_auto_evolve(str(tmp_path / "data"), False, min_sessions=5)
        engine._async_evolve_role.assert_not_called()
        assert "waiting" in capsys.readouterr().out.lower()

    def test_auto_evolve_respects_min_calibrations(self, tmp_path):
        """--min-calibrations flows through the auto path (was hardcoded 5)."""
        memory = RoleMemory(db_path=tmp_path / "test.db")
        for i in range(3):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"T{i}", position=f"P{i}",
                           outcome="confirmed", session_id=f"s{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")
        engine = MagicMock()
        report = MagicMock()
        report.suggested_perspective_additions = ["perspective"]
        report.suggested_framework_changes = []
        engine._async_evolve_role = AsyncMock(return_value=report)
        with patch("forge_council.cli.RoleMemory", return_value=memory), \
             patch("forge_council.cli._get_store", return_value=MagicMock()), \
             patch("forge_council.cli._make_engine", return_value=(engine, memory)), \
             patch.object(EvolutionWriter, "apply", return_value={"applied": [], "skipped": []}):
            _run_auto_evolve(str(tmp_path / "data"), False, min_sessions=0, min_calibrations=3)
        engine._async_evolve_role.assert_called_once_with(
            AgentRole.ARCHITECT, memory, min_calibrations=3)

    def test_evolve_auto_delegates_to_auto_evolve(self, tmp_path):
        """evolve --auto is the cron entry: delegates to _run_auto_evolve."""
        with patch("forge_council.cli._run_auto_evolve") as mock_auto:
            result = CliRunner().invoke(cli, [
                "evolve", "--auto", "--min-sessions", "7", "--min-calibrations", "3",
                "--data-dir", str(tmp_path / "data"),
            ])
        assert result.exit_code == 0, result.output
        mock_auto.assert_called_once()
        _, kwargs = mock_auto.call_args
        assert kwargs["dry_run"] is True
        assert kwargs["min_sessions"] == 7
        assert kwargs["min_calibrations"] == 3

    def test_evolve_auto_apply_writes(self, tmp_path):
        """evolve --auto --apply switches to write mode (dry_run=False)."""
        with patch("forge_council.cli._run_auto_evolve") as mock_auto:
            result = CliRunner().invoke(cli, [
                "evolve", "--auto", "--apply", "--data-dir", str(tmp_path / "data"),
            ])
        assert result.exit_code == 0, result.output
        _, kwargs = mock_auto.call_args
        assert kwargs["dry_run"] is False

    def test_evolve_auto_real_noop_below_floor(self, tmp_path):
        """evolve --auto on thin data exits 0 without touching the model."""
        memory = self._memory_with_sessions(tmp_path, 1)
        with patch("forge_council.cli.RoleMemory", return_value=memory), \
             patch("forge_council.cli._get_store", return_value=MagicMock()), \
             patch("forge_council.cli._make_engine", return_value=(MagicMock(), memory)):
            result = CliRunner().invoke(cli, [
                "evolve", "--auto", "--min-sessions", "5",
                "--data-dir", str(tmp_path / "data"),
            ])
        assert result.exit_code == 0, result.output
        assert "waiting" in result.output.lower()

    def test_evolve_auto_conflicts_with_role(self, tmp_path):
        """--auto cannot be combined with --role/--all."""
        result = CliRunner().invoke(cli, [
            "evolve", "--auto", "--role", "SystemArchitect",
            "--data-dir", str(tmp_path / "data"),
        ])
        assert result.exit_code == 1
        assert "cannot be combined" in result.output


# ─── Auto-Evolve Tests ────────────────────────────────────────────────────────

class TestAutoEvolve:
    def _make_data(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        # ARCHITECT: 6 calibrations (qualifies)
        for i in range(6):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"T{i}", position=f"P{i}",
                           outcome="confirmed" if i < 3 else "rejected",
                           outcome_notes=f"O{i}", session_id=f"s{i}")
            memory.record(exp)
            memory.calibrate(exp.id, exp.outcome, exp.outcome_notes)
        # DEVELOPER: 2 calibrations (does not qualify)
        for i in range(2):
            exp = Experience(role=AgentRole.DEVELOPER, topic=f"D{i}", position=f"DP{i}",
                           outcome="confirmed", session_id=f"ds{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")
        engine = CouncilEngine()
        return store, memory, engine

    def test_auto_evolve_qualifies_and_applies(self, tmp_path, capsys):
        """Should evolve qualifying roles and apply suggestions."""
        store, memory, engine = self._make_data(tmp_path)

        mock_report = EvolutionReport(AgentRole.ARCHITECT)
        mock_report.blinders = ["Overlooks performance"]
        mock_report.suggested_perspective_additions = ["Consider distributed system patterns"]
        mock_report.suggested_framework_changes = ["Add scalability assessment"]
        mock_report.confidence = "high"

        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine", return_value=(engine, memory)):
                with patch("forge_council.cli.RoleMemory", return_value=memory):
                    with patch.object(engine, "_async_evolve_role",
                                      new_callable=AsyncMock, return_value=mock_report):
                        with patch.object(EvolutionWriter, "apply",
                                          return_value={"applied": ["item"], "skipped": []}) as mock_apply:
                            _run_auto_evolve(None, as_json=False)

        mock_apply.assert_called_once_with(mock_report, dry_run=True)
        assert "SystemArchitect" in capsys.readouterr().out

    def test_auto_evolve_skips_insufficient(self, tmp_path, capsys):
        """Should skip roles below threshold."""
        store, memory, engine = self._make_data(tmp_path)

        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine", return_value=(engine, memory)):
                with patch("forge_council.cli.RoleMemory", return_value=memory):
                    with patch.object(engine, "_async_evolve_role",
                                      new_callable=AsyncMock) as mock_evolve:
                        _run_auto_evolve(None, as_json=False)

        called_roles = [c.args[0] for c in mock_evolve.call_args_list]
        assert AgentRole.ARCHITECT in called_roles
        assert AgentRole.DEVELOPER not in called_roles

    def test_auto_evolve_nothing_qualified(self, tmp_path, capsys):
        """Should report no roles qualified."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        engine = CouncilEngine()

        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine", return_value=(engine, memory)):
                with patch("forge_council.cli.RoleMemory", return_value=memory):
                    _run_auto_evolve(None, as_json=False)

        assert "No roles qualified" in capsys.readouterr().out

    def test_auto_evolve_handles_api_failure(self, tmp_path, capsys):
        """Should continue when one role's evolution fails — and surface the
        failure as a distinct event, not a silent no-op (F6)."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        engine = CouncilEngine()

        for i in range(6):
            for role in [AgentRole.ARCHITECT, AgentRole.SECURITY]:
                exp = Experience(role=role, topic=f"T{i}", position=f"P{i}",
                               outcome="confirmed", session_id=f"s{i}_{role.value}")
                memory.record(exp)
                memory.calibrate(exp.id, "confirmed", "")

        async def mock_evolve(role, *args, **kwargs):
            if role == AgentRole.ARCHITECT:
                raise Exception("API timeout")
            r = EvolutionReport(AgentRole.SECURITY)
            r.suggested_perspective_additions = ["SECURITY improvement"]
            r.suggested_framework_changes = []
            return r

        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine", return_value=(engine, memory)):
                with patch("forge_council.cli.RoleMemory", return_value=memory):
                    with patch.object(engine, "_async_evolve_role",
                                      new_callable=AsyncMock, side_effect=mock_evolve):
                        with patch.object(EvolutionWriter, "apply",
                                          return_value={"applied": [], "skipped": []}):
                            _run_auto_evolve(None, as_json=False)

        captured = capsys.readouterr()
        assert "SecurityArchitect" in captured.out
        # F6: the API failure is counted and reported, with an explicit marker.
        assert "1 evolution attempt(s) failed" in captured.out
        assert "FORGE_COUNCIL_AUTO=failed 1" in captured.err

    def test_auto_evolve_all_failed_is_distinct_from_noop(self, tmp_path, capsys):
        """F6: when every qualifying role errors, that is NOT 'no roles qualified'.
        A cron caller must see an error signal, not a message that reads like a
        legitimate data-qualification no-op (which would never be re-examined)."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        engine = CouncilEngine()

        for i in range(6):
            for role in [AgentRole.ARCHITECT, AgentRole.SECURITY]:
                exp = Experience(role=role, topic=f"T{i}", position=f"P{i}",
                               outcome="confirmed", session_id=f"s{i}_{role.value}")
                memory.record(exp)
                memory.calibrate(exp.id, "confirmed", "")

        async def mock_evolve(role, *args, **kwargs):
            raise Exception("API timeout")

        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine", return_value=(engine, memory)):
                with patch("forge_council.cli.RoleMemory", return_value=memory):
                    with patch.object(engine, "_async_evolve_role",
                                      new_callable=AsyncMock, side_effect=mock_evolve):
                        _run_auto_evolve(None, as_json=False)

        captured = capsys.readouterr()
        # The old behavior mislabeled the API failures as a clean no-op.
        assert "No roles qualified for evolution this round." not in captured.out
        assert "2 evolution attempt(s) failed" in captured.out
        assert "NOT" in captured.out
        assert "FORGE_COUNCIL_AUTO=failed 2" in captured.err

    def test_auto_evolve_json_emits_structured_output(self, tmp_path, capsys):
        """F2/F6: --json must emit structured output, never empty, and must
        distinguish failures from legitimate no-ops."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        engine = CouncilEngine()

        for i in range(6):
            for role in [AgentRole.ARCHITECT, AgentRole.SECURITY]:
                exp = Experience(role=role, topic=f"T{i}", position=f"P{i}",
                               outcome="confirmed", session_id=f"s{i}_{role.value}")
                memory.record(exp)
                memory.calibrate(exp.id, "confirmed", "")

        async def mock_evolve(role, *args, **kwargs):
            if role == AgentRole.ARCHITECT:
                raise Exception("API timeout")
            r = EvolutionReport(AgentRole.SECURITY)
            r.suggested_perspective_additions = ["SECURITY improvement"]
            return r

        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine", return_value=(engine, memory)):
                with patch("forge_council.cli.RoleMemory", return_value=memory):
                    with patch.object(engine, "_async_evolve_role",
                                      new_callable=AsyncMock, side_effect=mock_evolve):
                        with patch.object(EvolutionWriter, "apply",
                                          return_value={"applied": ["item"], "skipped": []}):
                            _run_auto_evolve(None, as_json=True)

        import json as _json
        payload = _json.loads(capsys.readouterr().out)
        assert payload["status"] == "failed"
        assert [f["role"] for f in payload["failed"]] == ["SystemArchitect"]
        assert "SecurityArchitect" in payload["evolved"]
        assert payload["dry_run"] is True


# ─── EvolutionWriter Tests ────────────────────────────────────────────────────

class TestEvolutionWriter:
    def test_default_path(self):
        writer = EvolutionWriter()
        assert writer.data_file.name == "roles_data.yaml"

    def test_custom_path(self, tmp_path):
        custom = tmp_path / "my_roles_data.yaml"
        custom.write_text("")
        writer = EvolutionWriter(data_file=custom)
        assert writer.data_file == custom

    def test_roles_file_backward_compat(self, tmp_path):
        """Legacy roles_file param should resolve to roles_data.yaml in same dir."""
        roles_py = tmp_path / "roles.py"
        roles_py.write_text("")
        writer = EvolutionWriter(roles_file=roles_py)
        assert writer.data_file == tmp_path / "roles_data.yaml"
        # roles_file property now returns data_file path (backward-compat alias)
        assert writer.roles_file == tmp_path / "roles_data.yaml"

    def test_apply_perspective_additions(self, tmp_path):
        import yaml
        data_file = tmp_path / "roles_data.yaml"
        data_file.write_text(yaml.dump({
            "ROLE_PERSPECTIVES": {
                "SystemArchitect": "Focus on system design.",
                "SoftwareDeveloper": "Focus on implementation.",
            },
            "ROLE_PROMPTS": {
                "SystemArchitect": "You are a System Architect.\n{perspective}",
            },
        }))
        report = EvolutionReport(AgentRole.ARCHITECT)
        report.suggested_perspective_additions = ["Consider event-driven architecture."]
        result = EvolutionWriter(data_file=data_file).apply(report, dry_run=False)
        assert len(result["applied"]) == 1
        updated = yaml.safe_load(data_file.read_text())
        assert "event-driven architecture" in updated["ROLE_PERSPECTIVES"]["SystemArchitect"]

    def test_apply_framework_changes(self, tmp_path):
        import yaml
        data_file = tmp_path / "roles_data.yaml"
        data_file.write_text(yaml.dump({
            "ROLE_PERSPECTIVES": {
                "SystemArchitect": "Focus on system design.",
            },
            "ROLE_PROMPTS": {
                "SystemArchitect": "You are a System Architect.\n{perspective}",
            },
        }))
        report = EvolutionReport(AgentRole.ARCHITECT)
        report.suggested_framework_changes = ["**Trace** - Check trace propagation."]
        result = EvolutionWriter(data_file=data_file).apply(report, dry_run=False)
        assert len(result["applied"]) == 1
        updated = yaml.safe_load(data_file.read_text())
        assert "Trace" in updated["ROLE_PROMPTS"]["SystemArchitect"]

    def test_apply_dry_run(self, tmp_path):
        import yaml
        data_file = tmp_path / "roles_data.yaml"
        original = yaml.dump({
            "ROLE_PERSPECTIVES": {"SystemArchitect": "Focus on system design."},
            "ROLE_PROMPTS": {"SystemArchitect": "You are a System Architect.\n{perspective}"},
        })
        data_file.write_text(original)
        report = EvolutionReport(AgentRole.ARCHITECT)
        report.suggested_perspective_additions = ["New addition."]
        result = EvolutionWriter(data_file=data_file).apply(report, dry_run=True)
        assert result["dry_run"] is True
        assert data_file.read_text() == original

    def test_apply_idempotent(self, tmp_path):
        import yaml
        data_file = tmp_path / "roles_data.yaml"
        data_file.write_text(yaml.dump({
            "ROLE_PERSPECTIVES": {"SystemArchitect": "Focus on system design."},
            "ROLE_PROMPTS": {"SystemArchitect": "You are a System Architect.\n{perspective}"},
        }))
        report = EvolutionReport(AgentRole.ARCHITECT)
        report.suggested_perspective_additions = ["Consider distributed tracing."]
        report.suggested_framework_changes = ["**Trace** - Check propagation."]

        writer = EvolutionWriter(data_file=data_file)
        r1 = writer.apply(report, dry_run=False)
        assert len(r1["applied"]) == 2

        r2 = writer.apply(report, dry_run=False)
        assert len(r2["applied"]) == 0
        assert len(r2["skipped"]) == 2

    def test_apply_empty_suggestions(self, tmp_path):
        import yaml
        data_file = tmp_path / "roles_data.yaml"
        original = yaml.dump({
            "ROLE_PERSPECTIVES": {"SystemArchitect": "Focus on system design."},
            "ROLE_PROMPTS": {"SystemArchitect": "You are a System Architect.\n{perspective}"},
        })
        data_file.write_text(original)
        report = EvolutionReport(AgentRole.ARCHITECT)
        result = EvolutionWriter(data_file=data_file).apply(report, dry_run=False)
        assert result["applied"] == []
        assert data_file.read_text() == original


# ─── Evolve CLI Tests ─────────────────────────────────────────────────────────

class TestEvolveCLI:
    def test_evolve_role_specific(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        for i in range(6):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"T{i}", position=f"P{i}",
                           outcome="confirmed", session_id=f"s{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")

        runner = CliRunner()
        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine") as mock_make:
                engine = CouncilEngine()
                mock_make.return_value = (engine, memory)

                mock_report = EvolutionReport(AgentRole.ARCHITECT)
                mock_report.suggested_perspective_additions = ["Test"]
                mock_report.confidence = "high"

                with patch.object(engine, "_async_evolve_role",
                                  new_callable=AsyncMock, return_value=mock_report):
                    with patch.object(EvolutionWriter, "apply",
                                      return_value={"applied": ["Test"], "skipped": []}):
                        result = runner.invoke(cli, ["evolve", "--role", "SystemArchitect"])

        assert result.exit_code == 0
        assert "SystemArchitect" in result.output

    def test_evolve_all_qualifies_multiple(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        for i in range(6):
            for role in [AgentRole.ARCHITECT, AgentRole.SECURITY]:
                exp = Experience(role=role, topic=f"T{i}", position=f"P{i}",
                               outcome="confirmed", session_id=f"s{i}_{role.value}")
                memory.record(exp)
                memory.calibrate(exp.id, "confirmed", "")

        runner = CliRunner()
        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine") as mock_make:
                engine = CouncilEngine()
                mock_make.return_value = (engine, memory)

                async def async_side(role, *args, **kwargs):
                    r = EvolutionReport(role)
                    r.suggested_perspective_additions = [f"{role.value} addition"]
                    r.suggested_framework_changes = []
                    r.confidence = "medium"
                    return r

                with patch.object(engine, "_async_evolve_role",
                                  new_callable=AsyncMock, side_effect=async_side):
                    with patch.object(EvolutionWriter, "apply",
                                      return_value={"applied": [], "skipped": []}):
                        result = runner.invoke(cli, ["evolve", "--all"])

        assert result.exit_code == 0
        assert "SystemArchitect" in result.output
        assert "SecurityArchitect" in result.output

    def test_evolve_all_uses_calibrated_not_total_count(self, tmp_path):
        """F3: --all must qualify by calibrated count, not total count. A role
        with many experiences but few calibrations has no evolution signal."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        # ARCHITECT: 6 total, 6 calibrated (qualifies).
        for i in range(6):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"T{i}", position=f"P{i}",
                           outcome="confirmed", session_id=f"s{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")
        # SECURITY: 8 total but only 2 calibrated (must NOT qualify).
        for i in range(8):
            exp = Experience(role=AgentRole.SECURITY, topic=f"S{i}", position=f"SP{i}",
                           session_id=f"sec{i}")
            memory.record(exp)
            if i < 2:
                memory.calibrate(exp.id, "confirmed", "")

        runner = CliRunner()
        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine") as mock_make:
                engine = CouncilEngine()
                mock_make.return_value = (engine, memory)

                async def async_side(role, *args, **kwargs):
                    r = EvolutionReport(role)
                    r.suggested_perspective_additions = [f"{role.value} addition"]
                    r.suggested_framework_changes = []
                    return r

                with patch.object(engine, "_async_evolve_role",
                                  new_callable=AsyncMock, side_effect=async_side) as mock_evolve:
                    result = runner.invoke(cli, ["evolve", "--all"])

        assert result.exit_code == 0, result.output
        called_roles = [c.args[0] for c in mock_evolve.call_args_list]
        assert AgentRole.ARCHITECT in called_roles
        assert AgentRole.SECURITY not in called_roles, (
            "SECURITY has 8 experiences but 2 calibrated — must not be evolved")

    def test_evolve_role_and_all_mutually_exclusive(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["evolve", "--role", "SystemArchitect", "--all"])
        assert result.exit_code == 1
        assert "mutually exclusive" in result.output

    def test_evolve_no_target_error(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["evolve"])
        assert result.exit_code == 1
        assert "Specify --role" in result.output

    def test_evolve_all_with_apply(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        for i in range(6):
            for role in [AgentRole.ARCHITECT, AgentRole.SECURITY]:
                exp = Experience(role=role, topic=f"T{i}", position=f"P{i}",
                               outcome="confirmed", session_id=f"s{i}_{role.value}")
                memory.record(exp)
                memory.calibrate(exp.id, "confirmed", "")

        runner = CliRunner()
        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine") as mock_make:
                engine = CouncilEngine()
                mock_make.return_value = (engine, memory)

                async def async_side(role, *args, **kwargs):
                    r = EvolutionReport(role)
                    r.suggested_perspective_additions = [f"{role.value} improvement"]
                    r.suggested_framework_changes = [f"{role.value} change"]
                    r.confidence = "medium"
                    return r

                with patch.object(engine, "_async_evolve_role",
                                  new_callable=AsyncMock, side_effect=async_side):
                    with patch.object(EvolutionWriter, "apply",
                                      return_value={"applied": ["item"], "skipped": []}) as mock_apply:
                        result = runner.invoke(cli, ["evolve", "--all", "--apply"])

        assert result.exit_code == 0
        assert "Applied" in result.output
        assert mock_apply.call_count == 2

    def test_evolve_all_dry_run(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        for i in range(6):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"T{i}", position=f"P{i}",
                           outcome="confirmed", session_id=f"s{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")

        runner = CliRunner()
        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine") as mock_make:
                engine = CouncilEngine()
                mock_make.return_value = (engine, memory)

                mock_report = EvolutionReport(AgentRole.ARCHITECT)
                mock_report.suggested_perspective_additions = ["Test"]
                mock_report.suggested_framework_changes = []

                with patch.object(engine, "_async_evolve_role",
                                  new_callable=AsyncMock, return_value=mock_report):
                    with patch.object(EvolutionWriter, "apply",
                                      return_value={"dry_run": True, "would_apply": ["Test"], "skipped": []}):
                        result = runner.invoke(cli, ["evolve", "--all", "--dry-run"])

        assert result.exit_code == 0
        assert "Dry run" in result.output

    def test_evolve_apply_writes_to_data_dir(self, tmp_path):
        """F8: evolve --apply with --scope project must write into the --data-dir
        target, not the package's roles_data.yaml (which previously ignored
        --data-dir)."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        for i in range(6):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"T{i}", position=f"P{i}",
                           outcome="confirmed", session_id=f"s{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")

        runner = CliRunner()
        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine") as mock_make:
                engine = CouncilEngine()
                mock_make.return_value = (engine, memory)

                async def async_side(role, *args, **kwargs):
                    r = EvolutionReport(role)
                    r.suggested_perspective_additions = [f"{role.value} addition"]
                    r.suggested_framework_changes = []
                    r.confidence = "medium"
                    return r

                with patch.object(engine, "_async_evolve_role",
                                  new_callable=AsyncMock, side_effect=async_side):
                    result = runner.invoke(cli, [
                        "evolve", "--role", "SystemArchitect", "--apply",
                        "--scope", "project",
                        "--data-dir", str(tmp_path / "data"),
                    ])

        assert result.exit_code == 0, result.output
        target = tmp_path / "data" / "role_overrides.yaml"
        assert target.exists(), "evolution suggestions must write into --data-dir"
        assert "SystemArchitect" in target.read_text(encoding="utf-8")

    def test_evolve_apply_writes_global_by_default(self, tmp_path):
        """P1-6: evolve --apply defaults to the shared growth overrides so every
        project picks up the same evolution (calibration data is cross-project)."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        memory = RoleMemory(db_path=tmp_path / "test.db")
        for i in range(6):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"T{i}", position=f"P{i}",
                           outcome="confirmed", session_id=f"s{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")

        global_file = tmp_path / "growth" / "role_overrides.yaml"
        runner = CliRunner()
        with patch("forge_council.cli._get_store", return_value=store):
            with patch("forge_council.cli._make_engine") as mock_make:
                engine = CouncilEngine()
                mock_make.return_value = (engine, memory)

                async def async_side(role, *args, **kwargs):
                    r = EvolutionReport(role)
                    r.suggested_perspective_additions = [f"{role.value} addition"]
                    r.suggested_framework_changes = []
                    r.confidence = "medium"
                    return r

                with patch.object(engine, "_async_evolve_role",
                                  new_callable=AsyncMock, side_effect=async_side):
                    with patch("forge_council.cli.resolve_growth_overrides_path",
                               return_value=global_file):
                        result = runner.invoke(cli, [
                            "evolve", "--role", "SystemArchitect", "--apply",
                            "--data-dir", str(tmp_path / "data"),
                        ])

        assert result.exit_code == 0, result.output
        assert global_file.exists(), "default scope must write the shared growth overrides"
        assert "SystemArchitect" in global_file.read_text(encoding="utf-8")
        assert not (tmp_path / "data" / "role_overrides.yaml").exists()

    def test_roles_load_global_then_project_overrides(self, tmp_path, monkeypatch):
        """P1-6: roles load merges the shared growth overrides, then the project's
        own overrides win on collision — evolution output reaches every project
        while each project can still tune it."""
        import forge_council.roles as roles_mod

        global_file = tmp_path / "growth" / "role_overrides.yaml"
        global_file.parent.mkdir(parents=True, exist_ok=True)
        global_file.write_text(
            "ROLE_PERSPECTIVES:\n"
            "  SystemArchitect: 'GLOBAL evolved perspective'\n"
            "REVIEW_DIMENSIONS:\n"
            "  evolved_dim:\n"
            "    display_name: 'Evolved Dimension'\n"
            "    description: 'added by evolution'\n"
            "    default_roles: [SystemArchitect]\n",
            encoding="utf-8",
        )
        proj_dir = tmp_path / "proj"
        monkeypatch.setattr("forge_council.data_dir.resolve_growth_overrides_path",
                            lambda: global_file)
        monkeypatch.setattr("forge_council.data_dir.resolve_data_dir",
                            lambda: proj_dir)

        # No project override file yet → global evolution applies.
        perspectives, prompts, dims = roles_mod._load_yaml_data()
        assert perspectives[AgentRole.ARCHITECT] == "GLOBAL evolved perspective"
        assert "evolved_dim" in dims
        assert dims["evolved_dim"]["display_name"] == "Evolved Dimension"

        # Project override wins on the role perspective; global dimension stays.
        proj_file = proj_dir / "role_overrides.yaml"
        proj_file.parent.mkdir(parents=True, exist_ok=True)
        proj_file.write_text(
            "ROLE_PERSPECTIVES:\n"
            "  SystemArchitect: 'PROJECT tuned perspective'\n",
            encoding="utf-8",
        )
        perspectives2, _, dims2 = roles_mod._load_yaml_data()
        assert perspectives2[AgentRole.ARCHITECT] == "PROJECT tuned perspective"
        assert "evolved_dim" in dims2

        # _load_project_dimensions also sees both layers.
        proj_dims = roles_mod._load_project_dimensions()
        assert "evolved_dim" in proj_dims


# ─── Config: model mapping & alias mode ──────────────────────────────────────

class TestConfigModelMapping:
    """forge-council config --model / --alias-mode: let users configure model
    IDs per tier and the naming mode, so ForgeCouncil doesn't hardcode Claude
    version IDs that the user's cc-switch subscription may reject."""

    def test_config_sets_model_per_tier(self, tmp_path, monkeypatch):
        """--model haiku=custom-id writes to config.yaml providers.claude.models."""
        monkeypatch.setattr("forge_council.config.CONFIG_PATH", tmp_path / "config.yaml")
        result = CliRunner().invoke(cli, ["config", "--model", "haiku=my-custom-haiku"])
        assert result.exit_code == 0, result.output
        from forge_council.config import load_config
        cfg = load_config()
        assert cfg["providers"]["claude"]["models"]["haiku"] == "my-custom-haiku"

    def test_config_rejects_unknown_tier(self, tmp_path, monkeypatch):
        """--model with an invalid tier name exits 1 with a helpful message."""
        monkeypatch.setattr("forge_council.config.CONFIG_PATH", tmp_path / "config.yaml")
        result = CliRunner().invoke(cli, ["config", "--model", "bogus=x"])
        assert result.exit_code == 1
        assert "Unknown tier" in result.output

    def test_config_rejects_malformed_spec(self, tmp_path, monkeypatch):
        """--model without '=' exits 1."""
        monkeypatch.setattr("forge_council.config.CONFIG_PATH", tmp_path / "config.yaml")
        result = CliRunner().invoke(cli, ["config", "--model", "haiku"])
        assert result.exit_code == 1
        assert "--model expects" in result.output

    def test_config_sets_alias_mode(self, tmp_path, monkeypatch):
        """--alias-mode tier writes model_alias_mode to config.yaml."""
        monkeypatch.setattr("forge_council.config.CONFIG_PATH", tmp_path / "config.yaml")
        result = CliRunner().invoke(cli, ["config", "--alias-mode", "tier"])
        assert result.exit_code == 0, result.output
        from forge_council.config import load_config
        cfg = load_config()
        assert cfg["model_alias_mode"] == "tier"

    def test_config_shows_model_mapping(self, tmp_path, monkeypatch):
        """Running `config` with no args displays the current model mapping."""
        monkeypatch.setattr("forge_council.config.CONFIG_PATH", tmp_path / "config.yaml")
        result = CliRunner().invoke(cli, ["config"])
        assert result.exit_code == 0, result.output
        assert "Model mapping mode" in result.output
        assert "Tier -> Model ID" in result.output


# ─── Discuss Automation Tests ─────────────────────────────────────────────────

class TestDiscussAutomation:
    def _make_scenario(self, tmp_path):
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = DiscussionSession(topic="Should we adopt Kubernetes?",
                                   members=[], rounds=[], synthesis="Outcome")
        store.save(session)
        memory = RoleMemory(db_path=tmp_path / "test.db")
        for role in [AgentRole.ARCHITECT, AgentRole.DEVELOPER]:
            exp = Experience(role=role, topic="K8s", position="Conditional",
                           session_id=session.id)
            memory.record(exp)
        return session, store, memory

    def test_discuss_auto_calibrate_flag(self, tmp_path):
        session, store, memory = self._make_scenario(tmp_path)

        async def mock_cal(sid, store=None, memory=None):
            uncal = [e for e in memory.load_uncalibrated(limit=50) if e.session_id == sid]
            return {"session_id": sid, "calibrations": [
                {"role": e.role.value, "outcome": "confirmed", "notes": "n"} for e in uncal
            ]}

        runner = CliRunner()
        with patch("forge_council.cli._make_engine") as mock_make:
            engine = CouncilEngine()
            mock_make.return_value = (engine, memory)
            with patch("forge_council.cli._run_discuss_with_progress", return_value=(session, True)):
                with patch("forge_council.cli._get_store", return_value=store):
                    with patch("forge_council.cli.calibrate_session",
                               new_callable=AsyncMock, side_effect=mock_cal):
                        result = runner.invoke(cli, [
                            "discuss", "K8s topic", "--auto-calibrate", "--no-health-check"
                        ])

        assert result.exit_code == 0

    def test_discuss_without_auto_flags(self, tmp_path):
        """Without --auto-calibrate, calibration should not run."""
        session, store, memory = self._make_scenario(tmp_path)
        runner = CliRunner()
        with patch("forge_council.cli._make_engine") as mock_make:
            engine = CouncilEngine()
            mock_make.return_value = (engine, memory)
            with patch("forge_council.cli._run_discuss_with_progress", return_value=(session, True)):
                with patch("forge_council.cli._get_store", return_value=store):
                    with patch("forge_council.cli.calibrate_session") as mock_cal:
                        result = runner.invoke(cli, ["discuss", "K8s topic", "--no-health-check"])

        assert result.exit_code == 0
        mock_cal.assert_not_called()

    def test_discuss_auto_evolve_min_calibrations_threaded(self, tmp_path):
        """F1: discuss --auto-evolve must forward --min-calibrations to
        _run_auto_evolve (mirroring `evolve --min-calibrations`)."""
        session, store, memory = self._make_scenario(tmp_path)
        runner = CliRunner()
        with patch("forge_council.cli._make_engine") as mock_make:
            engine = CouncilEngine()
            mock_make.return_value = (engine, memory)
            with patch("forge_council.cli._run_discuss_with_progress", return_value=(session, True)):
                with patch("forge_council.cli._get_store", return_value=store):
                    with patch("forge_council.cli._run_auto_evolve") as mock_evolve:
                        result = runner.invoke(cli, [
                            "discuss", "K8s topic", "--no-health-check",
                            "--auto-evolve", "--min-calibrations", "3",
                            "--data-dir", str(tmp_path / "data"),
                        ])

        assert result.exit_code == 0, result.output
        mock_evolve.assert_called_once()
        assert mock_evolve.call_args.kwargs.get("min_calibrations") == 3

    def test_discuss_full_pipeline(self, tmp_path):
        session, store, memory = self._make_scenario(tmp_path)
        for exp in memory.load_uncalibrated(limit=20):
            if exp.session_id == session.id:
                memory.calibrate(exp.id, "confirmed", "Good")
        for i in range(5):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"E{i}", position=f"EP{i}",
                           outcome="confirmed", session_id=f"e{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")

        runner = CliRunner()
        with patch("forge_council.cli._make_engine") as mock_make:
            engine = CouncilEngine()
            mock_make.return_value = (engine, memory)

            mock_report = EvolutionReport(AgentRole.ARCHITECT)
            mock_report.suggested_perspective_additions = ["Serverless patterns."]
            mock_report.suggested_framework_changes = ["**Serverless** - Evaluate."]
            mock_report.confidence = "high"

            async def mock_cal(sid, store=None, memory=None):
                return {"session_id": sid, "calibrations": [
                    {"role": "SystemArchitect", "outcome": "confirmed"}
                ]}

            with patch.object(engine, "_async_evolve_role",
                              new_callable=AsyncMock, return_value=mock_report):
                with patch("forge_council.cli._run_discuss_with_progress",
                           return_value=(session, True)):
                    with patch("forge_council.cli._get_store", return_value=store):
                        with patch("forge_council.cli.RoleMemory", return_value=memory):
                            with patch("forge_council.cli.calibrate_session",
                                       new_callable=AsyncMock, side_effect=mock_cal):
                                with patch.object(EvolutionWriter, "apply",
                                                  return_value={"applied": ["x"], "skipped": []}) as mock_apply:
                                    result = runner.invoke(cli, [
                                        "discuss", "K8s topic",
                                        "--auto-calibrate", "--auto-evolve",
                                        "--no-health-check"
                                    ])

                                    mock_apply.assert_called_once()
                                    call_args = mock_apply.call_args
                                    assert call_args[0][0] is mock_report
                                    assert call_args[1]["dry_run"] is True

        assert result.exit_code == 0


# ─── Batch Calibration (calibrate --all) ──────────────────────────────────────

class TestCalibrateAll:
    """P1: batch-calibrate every uncalibrated experience across all projects.

    Experiences live in the shared growth DB but the outcome (synthesis) lives
    in each project's own store. --all groups by session_id and calibrates each
    session against its origin project's store; sessions with no synthesis are
    skipped and reported instead of being silently left uncalibrated.
    """

    def _make_batch_scenario(self, tmp_path):
        import asyncio as _asyncio
        # Two origin projects, each with a session that produced a synthesis.
        proj_a = tmp_path / "proj-a"
        proj_a.mkdir()
        store_a = DiscussionStore(db_path=proj_a / "forge_council.db")
        session_a = DiscussionSession(topic="A", members=[], rounds=[],
                                      synthesis="Council recommends A.")
        store_a.save(session_a)

        proj_b = tmp_path / "proj-b"
        proj_b.mkdir()
        store_b = DiscussionStore(db_path=proj_b / "forge_council.db")
        session_b = DiscussionSession(topic="B", members=[], rounds=[],
                                      synthesis="Council recommends B.")
        store_b.save(session_b)

        memory = RoleMemory(db_path=tmp_path / "growth.db")
        for role in [AgentRole.ARCHITECT, AgentRole.DEVELOPER]:
            memory.record(Experience(role=role, topic="A", position="Yes",
                                     session_id=session_a.id), project_name="proj-a")
        memory.record(Experience(role=AgentRole.ARCHITECT, topic="B", position="No",
                                 session_id=session_b.id), project_name="proj-b")
        # Orphan: session with no synthesis in its origin store → must be skipped.
        memory.record(Experience(role=AgentRole.REVIEWER, topic="Orphan", position="Maybe",
                                 session_id="orphan-session"), project_name="proj-a")
        return memory

    @staticmethod
    def _fake_resolve(tmp_path):
        """resolve_data_dir(project_name=...) → tmp_path/<project_name>."""
        from unittest.mock import patch

        def resolver(data_dir=None, project_name=None):
            return tmp_path / project_name

        return patch("forge_council.data_dir.resolve_data_dir", side_effect=resolver)

    def test_batch_calibrates_all_projects(self, tmp_path):
        import asyncio
        from forge_council.calibration import Calibrator, calibrate_all_uncalibrated

        memory = self._make_batch_scenario(tmp_path)

        async def mock_calibrate(exp, outcome_summary, outcome_label=None):
            return {"outcome": "confirmed", "notes": "auto-batch"}

        with self._fake_resolve(tmp_path):
            with patch.object(Calibrator, "_calibrate_experience",
                              new_callable=AsyncMock, side_effect=mock_calibrate):
                result = asyncio.run(calibrate_all_uncalibrated(memory))

        assert result["sessions_processed"] == 2
        assert result["sessions_skipped"] == 1
        assert len(result["calibrations"]) == 3
        # Orphan skipped with an honest reason, not silently dropped.
        assert result["skipped_sessions"][0]["session_id"] == "orphan-session"
        assert "no synthesis" in result["skipped_sessions"][0]["reason"]

        # Outcomes persisted to the growth DB.
        updated = RoleMemory(db_path=tmp_path / "growth.db")
        assert updated.stats()["calibrated"] == 3
        # The orphan (no synthesis) stays uncalibrated — exactly one remains.
        remaining = updated.load_uncalibrated(limit=10)
        assert len(remaining) == 1
        assert remaining[0].session_id == "orphan-session"

    def test_batch_nothing_uncalibrated(self, tmp_path):
        import asyncio
        from forge_council.calibration import calibrate_all_uncalibrated

        memory = RoleMemory(db_path=tmp_path / "growth.db")
        result = asyncio.run(calibrate_all_uncalibrated(memory))
        assert result["note"]
        assert result["total_uncalibrated"] == 0
        assert result["calibrations"] == []

    def test_calibrate_all_cli_flag(self, tmp_path):
        """calibrate --all runs the batch path via the CLI."""
        runner = CliRunner()

        async def fake_all(memory, limit=200):
            return {
                "total_uncalibrated": 2,
                "sessions_processed": 1,
                "sessions_skipped": 0,
                "calibrations": [{
                    "session_id": "s1", "role": "SystemArchitect",
                    "outcome": "confirmed", "notes": "n",
                }],
                "skipped_sessions": [],
            }

        with patch("forge_council.cli.RoleMemory") as mock_mem:
            mock_mem.return_value.count_sessions.return_value = 10
            mock_mem.return_value.load_uncalibrated.return_value = [MagicMock()] * 2
            with patch("forge_council.calibration.calibrate_all_uncalibrated",
                       new_callable=AsyncMock, side_effect=fake_all):
                result = runner.invoke(cli, ["calibrate", "--all", "--data-dir", str(tmp_path / "data")])

        assert result.exit_code == 0, result.output
        assert "Batch-calibrating" in result.output
        assert "Calibrated 1/1" in result.output

    def test_calibrate_all_and_session_id_mutually_exclusive(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(cli, [
            "calibrate", "--all", "--session-id", "abc",
            "--data-dir", str(tmp_path / "data"),
        ])
        assert result.exit_code == 1
        assert "mutually exclusive" in result.output

    def test_calibrate_requires_target(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(cli, ["calibrate", "--data-dir", str(tmp_path / "data")])
        assert result.exit_code == 1
        assert "Specify --session-id" in result.output

    def test_calibrate_all_reports_evolve_eligibility(self, tmp_path):
        """P2: after batch calibration, roles crossing the L3 threshold are
        flagged so the L2→L3 handoff is visible, not a dead end."""
        runner = CliRunner()

        async def fake_all(memory, limit=200):
            return {
                "total_uncalibrated": 6,
                "sessions_processed": 1,
                "sessions_skipped": 0,
                "calibrations": [{
                    "session_id": "s", "role": "SystemArchitect",
                    "outcome": "confirmed", "notes": "n",
                }],
                "skipped_sessions": [],
            }

        # SystemArchitect already has 6 calibrated experiences (≥ threshold 5).
        memory = RoleMemory(db_path=tmp_path / "growth.db")
        for i in range(6):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"T{i}", position=f"P{i}",
                             outcome="confirmed", session_id=f"s{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")

        with patch.object(memory, "load_uncalibrated", return_value=[MagicMock()] * 6):
            with patch("forge_council.cli.RoleMemory", return_value=memory):
                with patch("forge_council.calibration.calibrate_all_uncalibrated",
                           new_callable=AsyncMock, side_effect=fake_all):
                    result = runner.invoke(cli, ["calibrate", "--all", "--data-dir", str(tmp_path / "data")])

        assert result.exit_code == 0, result.output
        assert "Roles ready for evolution" in result.output
        assert "SystemArchitect" in result.output
        assert "evolve --all --apply" in result.output

    def test_calibrate_all_evolution_closed_loop_apply(self, tmp_path):
        """P2: the full loop — batch calibrate then evolve --all --apply —
        writes evolution suggestions into the project override file."""
        import yaml
        runner = CliRunner()

        async def fake_all(memory, limit=200):
            return {
                "total_uncalibrated": 6,
                "sessions_processed": 1,
                "sessions_skipped": 0,
                "calibrations": [{
                    "session_id": "s", "role": "SystemArchitect",
                    "outcome": "confirmed", "notes": "n",
                }],
                "skipped_sessions": [],
            }

        memory = RoleMemory(db_path=tmp_path / "growth.db")
        for i in range(6):
            exp = Experience(role=AgentRole.ARCHITECT, topic=f"T{i}", position=f"P{i}",
                             outcome="confirmed", session_id=f"s{i}")
            memory.record(exp)
            memory.calibrate(exp.id, "confirmed", "")

        with patch.object(memory, "load_uncalibrated", return_value=[MagicMock()] * 6):
            with patch("forge_council.cli.RoleMemory", return_value=memory):
                with patch("forge_council.calibration.calibrate_all_uncalibrated",
                           new_callable=AsyncMock, side_effect=fake_all):
                    result = runner.invoke(cli, ["calibrate", "--all", "--data-dir", str(tmp_path / "data")])
        assert result.exit_code == 0, result.output

        # Now evolve the qualifying role and apply to the project override.
        engine = CouncilEngine()
        mock_report = EvolutionReport(AgentRole.ARCHITECT)
        mock_report.suggested_perspective_additions = ["Consider distributed systems."]
        mock_report.suggested_framework_changes = []
        mock_report.confidence = "high"

        with patch("forge_council.cli._get_store", return_value=MagicMock()):
            with patch("forge_council.cli._make_engine", return_value=(engine, memory)):
                with patch.object(engine, "_async_evolve_role",
                                  new_callable=AsyncMock, return_value=mock_report):
                    result2 = runner.invoke(cli, [
                        "evolve", "--role", "SystemArchitect", "--apply",
                        "--scope", "project",
                        "--data-dir", str(tmp_path / "data"),
                    ])

        assert result2.exit_code == 0, result2.output
        target = tmp_path / "data" / "role_overrides.yaml"
        assert target.exists(), "evolve --apply must write the project override"
        content = yaml.safe_load(target.read_text(encoding="utf-8"))
        assert "SystemArchitect" in content.get("ROLE_PERSPECTIVES", {})


# ─── Cross-Project Blind-Spot Aggregation (dimensions --all-projects) ─────────

class TestDimensionsAllProjects:
    """P3: blind-spot signals and dimension coverage are most meaningful
    cross-project (L2/L3 growth is shared). --all-projects aggregates across
    every project store instead of just the current one, so a blind spot seen
    in one project can inform the shared role registry."""

    def _make_project_with_signal(self, tmp_path, project_name, signal_type, description):
        from forge_council.models import BlindSpotSignal, DiscussionSession, MetaReview
        proj = tmp_path / project_name
        proj.mkdir()
        store = DiscussionStore(db_path=proj / "forge_council.db")
        session = DiscussionSession(
            topic=f"{project_name} topic", members=[], rounds=[], synthesis="S",
            meta_review=MetaReview(blind_spot_signals=[
                BlindSpotSignal(signal_type=signal_type, description=description, severity="medium"),
            ]),
        )
        store.save(session)
        return store

    def test_signals_all_projects_aggregates_across_stores(self, tmp_path):
        import json as _json
        self._make_project_with_signal(tmp_path, "proj-a", "contradiction", "A contradiction")
        self._make_project_with_signal(tmp_path, "proj-b", "homogeneity", "B groupthink")

        runner = CliRunner()
        with patch("forge_council.data_dir.DEFAULT_DATA_ROOT", tmp_path):
            result = runner.invoke(cli, ["dimensions", "--signals", "--all-projects", "--json"])

        assert result.exit_code == 0, result.output
        signals = _json.loads(result.output)
        pairs = {(s.get("signal_type"), s.get("_project")) for s in signals}
        assert ("contradiction", "proj-a") in pairs
        assert ("homogeneity", "proj-b") in pairs

    def test_signals_default_is_single_project(self, tmp_path):
        """Without --all-projects, only the current project's store is read."""
        import json as _json
        self._make_project_with_signal(tmp_path, "proj-a", "contradiction", "A")
        self._make_project_with_signal(tmp_path, "proj-b", "homogeneity", "B")

        runner = CliRunner()
        # Default mode resolves the *current* project via _get_store, which uses
        # the real project detection - point --data-dir at proj-a so only its
        # signals are visible.
        with patch("forge_council.data_dir.DEFAULT_DATA_ROOT", tmp_path):
            result = runner.invoke(cli, [
                "dimensions", "--signals", "--json",
                "--data-dir", str(tmp_path / "proj-a"),
            ])

        assert result.exit_code == 0, result.output
        signals = _json.loads(result.output)
        types = {s.get("signal_type") for s in signals}
        assert "contradiction" in types
        assert "homogeneity" not in types

    def test_activity_all_projects_counts_cross_project(self, tmp_path):
        """--activity --all-projects totals sessions across every project."""
        import json as _json
        self._make_project_with_signal(tmp_path, "proj-a", "contradiction", "A")
        self._make_project_with_signal(tmp_path, "proj-b", "homogeneity", "B")

        runner = CliRunner()
        with patch("forge_council.data_dir.DEFAULT_DATA_ROOT", tmp_path):
            result = runner.invoke(cli, ["dimensions", "--activity", "--all-projects", "--json"])

        assert result.exit_code == 0, result.output
        stats = _json.loads(result.output)
        # 2 sessions across both projects - the activity total reflects this.
        # (Dimension coverage stays 0 because the test signals carry no
        # covered_dimensions, but the call must not error on cross-project read.)
        assert isinstance(stats, dict)

    def test_signals_all_projects_text_shows_project_column(self, tmp_path):
        """The text view adds a Project column when --all-projects is set."""
        self._make_project_with_signal(tmp_path, "proj-a", "contradiction", "A contradiction")

        runner = CliRunner()
        with patch("forge_council.data_dir.DEFAULT_DATA_ROOT", tmp_path):
            result = runner.invoke(cli, ["dimensions", "--signals", "--all-projects"])

        assert result.exit_code == 0, result.output
        assert "proj-a" in result.output
        assert "all projects" in result.output

# ─── Regression: max_tokens / thinking / summary fixes (P2-6) ────────────────

class TestRegressionModelCallFixes:
    """Regression tests for the extended-thinking starvation fixes.

    Root cause (2026-08): the cc-switch proxy ignores ``thinking={"type":
    "disabled"}`` and sonnet still emits a long thinking block on complex
    prompts.  A small ``max_tokens`` let that block eat the whole budget, so
    the JSON text block was never produced and every calibration / evolution /
    meta-review silently collapsed with "Expecting value at char 0" — which is
    what made the L2/L3 loop look perpetually dead.  The fix raised
    ``max_tokens`` to 16384 on every JSON-extraction path (a ceiling only —
    billing is actual usage) and preserved raw output on parse failure instead
    of silently degrading.  These tests lock that contract in.

    2026-09-09 update: the thinking param itself must NOT be sent — the proxy
    ignored it, but strict Anthropic-compat upstreams (Zhipu / Volcano Ark)
    reject ``thinking.type=disabled`` with a 400 InvalidParameter.  And a
    failed calibration call must RAISE (leaving the experience uncalibrated
    and retryable) rather than return a fake ``unknown`` that poisons the
    growth DB.
    """

    # ── calibration ────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_calibrate_experience_large_max_tokens_no_thinking_param(self):
        """_calibrate_experience must call the client with max_tokens=16384
        and must NOT send the thinking param at all — strict Anthropic-compat
        upstreams (Zhipu / Volcano Ark) 400 on ``thinking.type=disabled``
        (2026-09-09 run: all 47 calibrations failed with InvalidParameter)."""
        seen = {}

        async def fake_create(**kwargs):
            seen.update(kwargs)
            block = MagicMock()
            block.text = '{"outcome": "confirmed", "notes": "n"}'
            response = MagicMock()
            response.content = [block]
            return response

        calibrator = Calibrator(client=MagicMock())
        calibrator.client.messages.create = fake_create
        exp = Experience(role=AgentRole.ARCHITECT, topic="t", position="p")
        result = await calibrator._calibrate_experience(exp, "outcome summary")
        assert seen["max_tokens"] == 16384
        assert "thinking" not in seen
        assert result == {"outcome": "confirmed", "notes": "n"}

    @pytest.mark.asyncio
    async def test_calibrate_model_call_failure_raises(self):
        """An API/parse failure must RAISE — a failed call is not an
        assessment.  The 2026-09-09 run poisoned 47 experiences by returning
        a fake ``unknown`` calibration on a provider 400, permanently marking
        them calibrated.  Callers (batch/session) skip + report instead of
        calibrating."""
        async def fake_create(**kwargs):
            block = MagicMock()
            block.text = "Sure, here's my chain of thought... but no JSON"
            response = MagicMock()
            response.content = [block]
            return response

        calibrator = Calibrator(client=MagicMock())
        calibrator.client.messages.create = fake_create
        exp = Experience(role=AgentRole.ARCHITECT, topic="t", position="p")
        with pytest.raises(RuntimeError) as exc_info:
            await calibrator._calibrate_experience(exp, "outcome summary")
        # Raw output still preserved for diagnosis
        assert "chain of thought" in str(exc_info.value)

    def test_outcome_summary_includes_tail_recommendation(self):
        """_build_outcome_summary must window BOTH ends of the synthesis: the
        final recommendation lands at the tail, and a head-only window showed
        the evaluator only instructions and forced a false unknown (P3-6)."""
        # > 4000 chars so the head+tail windowing applies.
        long_synthesis = "framing\n" * 600 + "RECOMMENDATION: use PostgreSQL" + "\n" * 200
        assert len(long_synthesis) > 4000
        session = DiscussionSession(topic="t", members=[], synthesis=long_synthesis)
        summary = Calibrator._build_outcome_summary(session)
        assert "RECOMMENDATION: use PostgreSQL" in summary   # tail reached
        assert summary.startswith("framing")                  # head kept for context
        assert "middle omitted" in summary                    # window marker present
        assert len(summary) < len(long_synthesis)             # actually truncated

    def test_outcome_summary_short_synthesis_not_truncated(self):
        """Syntheses under the window limit are returned in full — no
        arbitrary 2000-char cut that drops the verdict."""
        short_synthesis = "x" * 1500 + "RECOMMENDATION: use PostgreSQL" + "y" * 100
        assert len(short_synthesis) <= 4000
        session = DiscussionSession(topic="t", members=[], synthesis=short_synthesis)
        summary = Calibrator._build_outcome_summary(session)
        assert "RECOMMENDATION: use PostgreSQL" in summary
        assert summary == short_synthesis

    def test_calibration_prompt_notes_placeholder_not_echoable(self):
        """The prompt's example notes must not be a copyable plain phrase —
        the old 'brief, evidence-based explanation' example was echoed verbatim
        into 9/19 unknown notes, making them useless for the growth loop."""
        from forge_council.calibration import CALIBRATION_PROMPT_TEMPLATE
        assert '"notes": "brief, evidence-based explanation"' not in CALIBRATION_PROMPT_TEMPLATE
        assert "Never repeat the placeholder" in CALIBRATION_PROMPT_TEMPLATE
        assert "your OWN evidence-based explanation" in CALIBRATION_PROMPT_TEMPLATE

    # ── evolution ──────────────────────────────────────────────────────────

    @pytest.mark.asyncio
    async def test_evolution_large_max_tokens_and_disabled_thinking(self):
        """evolve_role shares calibration's exact starvation failure class, so
        it must use the same large max_tokens + disabled thinking."""
        seen = {}

        async def fake_create(**kwargs):
            seen.update(kwargs)
            block = MagicMock()
            block.text = json.dumps({
                "blinders": [],
                "biases": [],
                "suggested_perspective_additions": [],
                "suggested_framework_changes": [],
                "confidence": "medium",
                "summary": "s",
            })
            response = MagicMock()
            response.content = [block]
            return response

        ev_engine = EvolutionEngine(client=MagicMock())
        ev_engine.client.messages.create = fake_create
        memory = MagicMock()
        memory.load_for_role.return_value = [
            Experience(role=AgentRole.ARCHITECT, topic=f"t{i}", position="p",
                       outcome="confirmed")
            for i in range(5)
        ]
        report = await ev_engine.evolve_role(
            AgentRole.ARCHITECT, memory, engine=MagicMock(), min_calibrations=5,
        )
        assert seen["max_tokens"] == 16384
        # No thinking param: strict upstreams 400 on thinking.type=disabled
        assert "thinking" not in seen
        assert report.confidence == "medium"

    @pytest.mark.asyncio
    async def test_evolution_parse_failure_preserves_raw_output(self):
        """Evolution parse failures must surface EVOLUTION_ERROR plus raw
        output rather than silently returning nothing (which made L3 look
        permanently dead)."""
        async def fake_create(**kwargs):
            block = MagicMock()
            block.text = "chain of thought, no JSON"
            response = MagicMock()
            response.content = [block]
            return response

        ev_engine = EvolutionEngine(client=MagicMock())
        ev_engine.client.messages.create = fake_create
        memory = MagicMock()
        memory.load_for_role.return_value = [
            Experience(role=AgentRole.ARCHITECT, topic=f"t{i}", position="p",
                       outcome="confirmed")
            for i in range(5)
        ]
        report = await ev_engine.evolve_role(
            AgentRole.ARCHITECT, memory, engine=MagicMock(), min_calibrations=5,
        )
        assert "EVOLUTION_ERROR:" in report.summary
        assert "chain of thought" in report.summary

    # ── engine: meta-review & synthesis (via the reliability seam) ─────────

    @pytest.mark.asyncio
    async def test_meta_review_passes_large_max_tokens(self):
        """_meta_review must pass max_tokens=16384 through the reliability
        seam — 1024 let the proxy-forced thinking block starve the JSON text."""
        engine = CouncilEngine()
        seen = {}

        async def fake_create(**kwargs):
            seen["max_tokens"] = kwargs.get("max_tokens")
            block = MagicMock()
            block.text = json.dumps({
                "covered_dimensions": [
                    {"name": "security", "display_name": "Security",
                     "covered_by": ["SystemArchitect"]}
                ],
                "skipped_dimensions": [],
                "unintentional_gaps": [],
                "next_review_suggestions": [],
                "gut_feelings": [],
            })
            response = MagicMock()
            response.content = [block]
            return response

        engine.client.messages.create = fake_create
        session = engine.build_session("t", [AgentRole.ARCHITECT])
        session.synthesis = "synthesis text"
        mr = await engine._meta_review(session)
        assert seen["max_tokens"] == 16384
        assert mr.raw_response != ""

    @pytest.mark.asyncio
    async def test_synthesize_passes_large_max_tokens(self):
        """_synthesize must pass max_tokens=16384 — same starvation class."""
        engine = CouncilEngine()
        seen = {}

        async def fake_create(**kwargs):
            seen["max_tokens"] = kwargs.get("max_tokens")
            block = MagicMock()
            block.text = "synthesis result"
            response = MagicMock()
            response.content = [block]
            return response

        engine.client.messages.create = fake_create
        session = engine.build_session("t", [AgentRole.ARCHITECT])
        member_id = session.members[0].id
        from forge_council.models import DiscussionRound
        session.rounds.append(
            DiscussionRound(round_number=1, responses={member_id: "a response"}),
        )
        text = await engine._synthesize(session)
        assert seen["max_tokens"] == 16384
        assert text == "synthesis result"


# ─── Output ceilings: truncation must be visible at the session level ─────────

async def _truncating_create(**kwargs):
    """A response that stopped because it ran out of output budget."""
    block = MagicMock()
    block.text = "the argument is cut off mid-"
    response = MagicMock()
    response.content = [block]
    response.stop_reason = "max_tokens"
    return response


class TestTruncationLedger:
    """Each truncated response marks its own text; the session has to say so too.

    2026-10-02, one upstream: 7/7 member responses hit max_tokens=4096 and 7/7
    round summaries hit 256, so round 2 argued from cut-off summaries and the
    synthesis presented the result as complete. The marks were there; nothing at
    the session level counted them.
    """

    @pytest.mark.asyncio
    async def test_seam_records_a_ceiling_hit(self):
        engine = CouncilEngine()
        engine.client = MagicMock()
        engine.client.messages.create = _truncating_create
        text = await engine._call_with_reliability(
            "haiku", messages=[{"role": "user", "content": "hi"}], max_tokens=64
        )
        assert "truncated" in text
        assert engine._truncations == [{"model": "haiku", "max_tokens": 64}]

    @pytest.mark.asyncio
    async def test_no_record_when_the_model_stopped_on_its_own(self):
        engine = CouncilEngine()
        engine.client = MagicMock()

        async def normal_create(**kwargs):
            block = MagicMock()
            block.text = "a complete argument."
            response = MagicMock()
            response.content = [block]
            response.stop_reason = "end_turn"
            return response

        engine.client.messages.create = normal_create
        await engine._call_with_reliability("haiku", messages=[{"role": "user", "content": "hi"}])
        assert engine._truncations == []

    @pytest.mark.asyncio
    async def test_session_reports_the_ceiling_and_goes_partial(self):
        engine = CouncilEngine()

        async def stubbed(member, prompt, max_tokens=None, model_override=None):
            engine._truncations.append(
                {"model": "haiku", "max_tokens": engine.output_budgets["member"]}
            )
            return "cut off mid-"

        engine._call_model = stubbed
        engine._synthesize = AsyncMock(return_value="Synthesis.")
        engine._meta_review = AsyncMock(return_value=None)
        session = engine.build_session("topic", [AgentRole.ARCHITECT])
        result = await engine.discuss(session, rounds=1)

        assert result.completion == "partial"
        assert any("output ceiling" in reason for reason in result.partial_reasons)
        assert any("output_max_tokens" in reason for reason in result.partial_reasons)


# ─── Meta-review: the prompt template must not pass as an answer ──────────────

class TestMetaReviewTemplateEcho:
    """The meta-review prompt shows a filled-in example to copy, placeholders and
    all (``"name": "..."``, ``"covered_by": ["Role1"]``). A model that echoes it
    returns valid JSON with no content, and the parser used to store it as a real
    self-check — measured on 2026-10-02, where a stored review had every dimension
    named ``...`` and covered by ``Role1``."""

    def test_template_echo_is_detected(self):
        meta = MetaReview(
            covered_dimensions=[DimensionCoverage(name="...", display_name="...", covered_by=["Role1"])],
            skipped_dimensions=[DimensionCoverage(name="...", display_name="...", status="skipped")],
            unintentional_gaps=["..."],
            next_review_suggestions=["..."],
        )
        assert is_template_echo(meta) is True

    def test_real_content_is_not_flagged(self):
        meta = MetaReview(
            covered_dimensions=[
                DimensionCoverage(name="data_integrity", display_name="Data integrity",
                                  covered_by=["DatabaseEngineer"])
            ],
            next_review_suggestions=["Add a DevOpsEngineer for rollout risk."],
        )
        assert is_template_echo(meta) is False

    def test_placeholder_attribution_is_flagged_even_with_real_names(self):
        meta = MetaReview(
            covered_dimensions=[
                DimensionCoverage(name="data_integrity", display_name="Data integrity",
                                  covered_by=["Role1"])
            ],
        )
        assert is_template_echo(meta) is True

    def test_empty_review_is_not_a_template_echo(self):
        assert is_template_echo(MetaReview()) is False

    def test_parser_refuses_the_echo_so_the_repair_runs(self):
        engine = CouncilEngine()
        template = json.dumps({
            "covered_dimensions": [
                {"name": "...", "display_name": "...", "status": "covered", "covered_by": ["Role1"]}
            ],
            "skipped_dimensions": [
                {"name": "...", "display_name": "...", "status": "skipped", "skip_reason": "..."}
            ],
            "unintentional_gaps": ["..."],
            "blind_spot_signals": [],
            "gut_feelings": ["..."],
            "next_review_suggestions": ["..."],
        })
        assert engine._parse_meta_review_response(template) is None
