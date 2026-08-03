"""Tests for automation features: --auto-calibrate, --auto-evolve, --all."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from click.testing import CliRunner

from forge_council.cli import cli, _run_auto_calibrate, _run_auto_evolve
from forge_council.evolution import EvolutionReport, EvolutionWriter
from forge_council.engine import CouncilEngine
from forge_council.memory import RoleMemory
from forge_council.models import AgentRole, DiscussionSession, Experience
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
        """F8: evolve --apply must write into the --data-dir target, not the
        package's roles_data.yaml (which previously ignored --data-dir)."""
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
                        "--data-dir", str(tmp_path / "data"),
                    ])

        assert result.exit_code == 0, result.output
        target = tmp_path / "data" / "role_overrides.yaml"
        assert target.exists(), "evolution suggestions must write into --data-dir"
        assert "SystemArchitect" in target.read_text(encoding="utf-8")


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
