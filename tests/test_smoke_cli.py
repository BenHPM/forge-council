#!/usr/bin/env python3
"""P0 smoke-test baseline for ForgeCouncil.

Guards the CLI surface against regression:
- Fresh-install dependency completeness (click etc. must be importable)
- CLI command wiring (all commands registered, no import-time crashes)
- Dimension registry loads from roles_data.yaml
- auto_roster path returns valid AgentRole members (the effective_roles bug)
- _parse_roles handles comma-separated and auto tokens

These run without any API/proxy calls — they are the CI smoke baseline the
design review demanded.  Fast (<5s), run before the full 5-minute suite.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from forge_council import cli as cli_module
from forge_council.cli import _parse_roles
from forge_council.engine import CouncilEngine
from forge_council.models import AgentRole


# ─── Dependency completeness (fresh-install smoke) ───────────────────────────

def test_click_is_available_for_cli_entry() -> None:
    """Click must be importable — pyproject declares it, CLI entry depends on it."""
    import click  # noqa: F401  (raises ImportError if missing)


def test_cli_module_imports_without_error() -> None:
    """Importing the CLI module must not crash (catches YAML/deps/wiring issues)."""
    assert hasattr(cli_module, "cli")
    assert hasattr(cli_module, "main")


# ─── Command wiring ───────────────────────────────────────────────────────────

def test_root_help_lists_all_commands() -> None:
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, ["--help"])
    assert result.exit_code == 0, result.output
    for name in ("discuss", "calibrate", "evolve", "config", "dimensions",
                 "dimension-add", "history", "scan", "migrate", "project",
                 "audit", "growth-status", "growth-export", "growth-import"):
        assert name in result.output


def test_discuss_help_shows_boundedness_flags() -> None:
    """The boundedness flags must be wired into the discuss command."""
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, ["discuss", "--help"])
    assert result.exit_code == 0, result.output
    assert "--discussion-timeout" in result.output
    assert "--max-words" in result.output
    assert "--no-health-check" in result.output
    assert "--project-name" in result.output


def test_json_output_reports_completion_and_project(capsys) -> None:
    """Scheduled callers must see degradation and attribution in --json.

    Without these fields a cron job could only read ``success`` and would treat
    a partial (truncated / member-failed) discussion as a clean result — the
    exact failure class the 2026-10-24 audit found in cross-project calls.
    """
    import json as _json

    from forge_council.models import DiscussionSession

    engine = CouncilEngine()
    session = DiscussionSession(
        topic="t", members=[engine.create_member(AgentRole.ARCHITECT)]
    )
    session.completion = "partial"
    session.partial_reasons = ["one member hit the output ceiling"]
    cli_module._print_json(session, project="quant")

    data = _json.loads(capsys.readouterr().out)
    assert data["completion"] == "partial"
    assert data["partial_reasons"] == ["one member hit the output ceiling"]
    assert data["project"] == "quant"


def test_all_members_failed_emits_marker_from_session_state(tmp_path: Path, monkeypatch) -> None:
    """F5: all-members-failed must emit FORGE_COUNCIL_DONE=failed all_members_failed,
    derived from session.completion — the old len(errors)==len(responses) loop was
    unreachable (errors and responses are mutually exclusive; and the engine aborts
    the round BEFORE appending it, so rounds is empty on this path)."""
    def fake_run(engine, session, rounds, on_progress=None):
        session.completion = "failed"
        session.rounds = []  # engine aborts before appending the failed round
        session.partial_reasons = ["All 1 members failed — proxy down"]
        session.synthesis = None  # never reached _synthesize
        return session, False

    monkeypatch.setattr(cli_module, "_run_discuss_with_progress", fake_run)
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, [
        "discuss", "topic",
        "--roles", "SystemArchitect",
        "--rounds", "1",
        "--no-health-check",
        "--quiet",
        "--data-dir", str(tmp_path / "data"),
    ])
    assert result.exit_code == 0, result.output
    assert "FORGE_COUNCIL_DONE=failed all_members_failed" in result.stderr
    # The abort reason is surfaced (stdout via Rich), not silently dropped
    assert "proxy down" in result.output
    # Guidance fires even though no round was appended (was silent before)
    assert "All experts failed" in result.output


def test_all_members_failed_session_persists_without_crash(tmp_path: Path, monkeypatch) -> None:
    """A failed session (no synthesis) must still persist so history reflects the
    attempt — previously store.save crashed on synthesis=None."""
    def fake_run(engine, session, rounds, on_progress=None):
        session.completion = "failed"
        session.rounds = []
        session.partial_reasons = ["All 1 members failed — proxy down"]
        session.synthesis = None
        return session, False

    monkeypatch.setattr(cli_module, "_run_discuss_with_progress", fake_run)
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, [
        "discuss", "topic",
        "--roles", "SystemArchitect",
        "--rounds", "1",
        "--no-health-check",
        "--quiet",
        "--data-dir", str(tmp_path / "data"),
    ])
    assert result.exit_code == 0, result.output
    # Session appears in history (attempt is recorded, not silently lost)
    history = runner.invoke(cli_module.cli, ["history", "--data-dir", str(tmp_path / "data")])
    assert history.exit_code == 0, history.output
    assert "topic" in history.output


def test_partial_session_emits_partial_marker(tmp_path: Path, monkeypatch) -> None:
    """A degraded-but-usable discussion must emit FORGE_COUNCIL_DONE=partial."""
    def fake_run(engine, session, rounds, on_progress=None):
        session.completion = "partial"
        session.partial_reasons = ["Round 1: SecurityArchitect failed — proxy blip"]
        return session, True

    monkeypatch.setattr(cli_module, "_run_discuss_with_progress", fake_run)
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, [
        "discuss", "boundedness topic",
        "--roles", "SystemArchitect",
        "--rounds", "1",
        "--no-health-check",
        "--quiet",
        "--data-dir", str(tmp_path / "data"),
    ])
    assert result.exit_code == 0, result.output
    assert "FORGE_COUNCIL_DONE=partial" in result.stderr


def _invoke_with_capture(monkeypatch, tmp_path, *extra_args):
    """Run discuss and capture the engine's boundedness knobs seen by the runner."""
    captured: dict = {}

    def fake_run(engine, session, rounds, on_progress=None):
        captured["discussion_timeout"] = engine.discussion_timeout
        captured["response_budget_words"] = engine.response_budget_words
        return session, True

    monkeypatch.setattr(cli_module, "_run_discuss_with_progress", fake_run)
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, [
        "discuss", "bounded topic",
        "--roles", "SystemArchitect",
        "--rounds", "1",
        "--no-health-check",
        "--quiet",
        "--data-dir", str(tmp_path / "data"),
        *extra_args,
    ])
    assert result.exit_code == 0, result.output
    return captured


def test_skill_trigger_gets_default_discussion_deadline(tmp_path: Path, monkeypatch) -> None:
    """Skill-initiated discussions are architecturally bounded by default."""
    captured = _invoke_with_capture(monkeypatch, tmp_path, "--triggered-by", "skill")
    assert captured["discussion_timeout"] == cli_module.SKILL_DISCUSSION_TIMEOUT


def test_skill_trigger_explicit_timeout_overrides_default(tmp_path: Path, monkeypatch) -> None:
    captured = _invoke_with_capture(
        monkeypatch, tmp_path, "--triggered-by", "skill", "--discussion-timeout", "900",
    )
    assert captured["discussion_timeout"] == 900


def test_skill_trigger_zero_timeout_opts_out_of_bounded(tmp_path: Path, monkeypatch) -> None:
    """--discussion-timeout 0 explicitly requests unbounded."""
    captured = _invoke_with_capture(
        monkeypatch, tmp_path, "--triggered-by", "skill", "--discussion-timeout", "0",
    )
    assert captured["discussion_timeout"] is None


def test_non_skill_trigger_stays_unbounded_by_default(tmp_path: Path, monkeypatch) -> None:
    """Only the skill path gets the default deadline; CLI users keep legacy behavior."""
    captured = _invoke_with_capture(monkeypatch, tmp_path)
    assert captured["discussion_timeout"] is None


def test_dimensions_command_loads_registry(tmp_path: Path) -> None:
    """dimensions must load the REVIEW_DIMENSIONS registry from YAML."""
    runner = CliRunner()
    result = runner.invoke(
        cli_module.cli,
        ["dimensions", "--data-dir", str(tmp_path / "data")],
    )
    assert result.exit_code == 0, result.output
    # Registry is non-empty and includes core dimensions
    assert "execution_reliability" in result.output or "执行可靠性" in result.output


def test_config_command_runs_offline(tmp_path: Path) -> None:
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, ["config"])
    assert result.exit_code == 0, result.output
    assert len(result.output) > 0


def test_config_roles_replaces_default_roster(tmp_path, monkeypatch) -> None:
    """F7: config --roles must persist the default roster to config.yaml,
    and discuss without -r must consume it."""
    cfg = tmp_path / "config.yaml"
    monkeypatch.setattr("forge_council.config.CONFIG_PATH", cfg)
    runner = CliRunner()
    result = runner.invoke(cli_module.cli,
                           ["config", "--roles", "SecurityArchitect,SoftwareDeveloper"])
    assert result.exit_code == 0, result.output
    assert "Default roster set" in result.output
    import yaml as _yaml
    data = _yaml.safe_load(cfg.read_text(encoding="utf-8"))
    assert data["default_roles"] == ["SecurityArchitect", "SoftwareDeveloper"]

    # discuss without -r uses the configured roster
    captured: dict = {}

    def fake_run(engine, session, rounds, on_progress=None):
        captured["roles"] = [m.role.value for m in session.members]
        return session, True

    monkeypatch.setattr(cli_module, "_run_discuss_with_progress", fake_run)
    result = runner.invoke(cli_module.cli, [
        "discuss", "topic", "--rounds", "1", "--no-health-check", "--quiet",
        "--data-dir", str(tmp_path / "data"),
    ])
    assert result.exit_code == 0, result.output
    assert captured["roles"] == ["SecurityArchitect", "SoftwareDeveloper"]


def test_config_add_appends_to_default_roster(tmp_path, monkeypatch) -> None:
    """F7: config --add appends to the persisted roster (not a fake message)."""
    cfg = tmp_path / "config.yaml"
    monkeypatch.setattr("forge_council.config.CONFIG_PATH", cfg)
    runner = CliRunner()
    assert runner.invoke(cli_module.cli, ["config", "--roles", "SystemArchitect"]).exit_code == 0
    result = runner.invoke(cli_module.cli, ["config", "--add", "SecurityArchitect"])
    assert result.exit_code == 0, result.output
    assert "Default roster set" in result.output
    import yaml as _yaml
    data = _yaml.safe_load(cfg.read_text(encoding="utf-8"))
    assert data["default_roles"] == ["SystemArchitect", "SecurityArchitect"]


def test_config_add_existing_is_noop(tmp_path, monkeypatch) -> None:
    """F7: adding an already-present role is reported, not duplicated."""
    cfg = tmp_path / "config.yaml"
    monkeypatch.setattr("forge_council.config.CONFIG_PATH", cfg)
    runner = CliRunner()
    assert runner.invoke(cli_module.cli, ["config", "--roles", "SystemArchitect"]).exit_code == 0
    result = runner.invoke(cli_module.cli, ["config", "--add", "SystemArchitect"])
    assert result.exit_code == 0, result.output
    assert "already in the default roster" in result.output
    import yaml as _yaml
    data = _yaml.safe_load(cfg.read_text(encoding="utf-8"))
    assert data["default_roles"] == ["SystemArchitect"]


def test_history_empty_reports_cleanly(tmp_path: Path) -> None:
    """history on a fresh data dir must not crash."""
    runner = CliRunner()
    result = runner.invoke(
        cli_module.cli,
        ["history", "--data-dir", str(tmp_path / "fresh")],
    )
    assert result.exit_code == 0, result.output


def test_dimension_add_help_available() -> None:
    runner = CliRunner()
    result = runner.invoke(cli_module.cli, ["dimension-add", "--help"])
    assert result.exit_code == 0, result.output


# ─── Role parsing & auto_roster regression (the effective_roles bug) ─────────

def test_parse_roles_comma_separated() -> None:
    roles = _parse_roles(("SystemArchitect,SoftwareDeveloper", "TheOpponent"))
    assert roles == [AgentRole.ARCHITECT, AgentRole.DEVELOPER, AgentRole.REVIEWER]


def test_parse_roles_invalid_raises_usage_error() -> None:
    from click import BadParameter
    with pytest.raises(BadParameter):
        _parse_roles(("NotARole",))


def test_auto_roster_session_has_valid_effective_roles() -> None:
    """auto_roster must produce members with real AgentRole values (regression:
    effective_roles was previously polluted with a non-enum type, crashing the
    auto_roster path in the CLI)."""
    engine = CouncilEngine()
    session = engine.build_session(
        "评审分布式系统的一致性设计",
        roles=[],  # ignored when auto_roster=True
        auto_roster=True,
    )
    assert session.members, "auto_roster selected no members"
    for member in session.members:
        assert isinstance(member.role, AgentRole), (
            f"member.role is {type(member.role)!r}, expected AgentRole"
        )
        assert member.role.value, "empty role value"


# ─── Dimension activity (review Action Item 5) ───────────────────────────────

def test_dimensions_activity_flags_zero_hit_and_often_skipped(tmp_path: Path) -> None:
    """--activity must show every registry dimension, flag zero-hit ones as
    deprecated-eligible, and flag ≥50%-skipped ones as often-skipped."""
    from forge_council.models import DimensionCoverage, DiscussionSession, MetaReview
    from forge_council.store import DiscussionStore

    store = DiscussionStore(db_path=tmp_path / "data" / "forge_council.db")

    def _session_with(covered: list[tuple[str, str]], skipped: list[tuple[str, str]]) -> None:
        s = DiscussionSession(topic="activity", members=[], mode="standard")
        s.meta_review = MetaReview(
            covered_dimensions=[
                DimensionCoverage(name=n, display_name=d, status="covered") for n, d in covered
            ],
            skipped_dimensions=[
                DimensionCoverage(name=n, display_name=d, status="skipped", skip_reason="scope")
                for n, d in skipped
            ],
        )
        store.save(s)

    # Session A: security covered once. Session B: knowledge_management covered
    # once AND skipped once → 50% skipped. documentation only ever skipped.
    _session_with([("security", "安全")], [("documentation", "文档")])
    _session_with([("knowledge_management", "知识管理")], [("knowledge_management", "知识管理"), ("documentation", "文档")])

    runner = CliRunner()
    result = runner.invoke(
        cli_module.cli,
        ["dimensions", "--activity", "--data-dir", str(tmp_path / "data")],
    )
    assert result.exit_code == 0, result.output
    # Registry-backed: security (hit) and documentation (zero-hit) both visible.
    assert "security" in result.output
    assert "documentation" in result.output
    assert "deprecated-eligible" in result.output       # documentation + all untouched dims
    assert "often-skipped" in result.output             # knowledge_management 1/2 skipped
    assert "50%" in result.output                       # security & knowledge_management 1/2 hits


def test_dimensions_activity_json_empty_data(tmp_path: Path) -> None:
    """--activity --json on a fresh data dir must return the seeded registry, not crash."""
    runner = CliRunner()
    result = runner.invoke(
        cli_module.cli,
        ["dimensions", "--activity", "--json", "--data-dir", str(tmp_path / "fresh")],
    )
    assert result.exit_code == 0, result.output
    import json as _json
    payload = _json.loads(result.output)
    assert "security" in payload
    assert payload["security"]["covered"] == 0


# ─── Persist / save failure honesty (review finding F4) ───────────────────────

def test_persist_only_save_failure_is_a_hard_failure(tmp_path, monkeypatch) -> None:
    """persist-only must emit a failed marker + exit 1 when the save fails, not
    claim FORGE_COUNCIL_DONE=persisted (which silently breaks L2/L3)."""
    from unittest.mock import MagicMock

    from forge_council.engine import CouncilEngine
    from forge_council.memory import RoleMemory

    memory = RoleMemory(db_path=tmp_path / "growth.db")
    engine = CouncilEngine(memory=memory)
    engine.client = MagicMock()  # not used in persist-only
    monkeypatch.setattr(cli_module, "_make_engine", lambda data_dir=None: (engine, memory))

    failing_store = MagicMock()
    failing_store.save.side_effect = OSError("disk full")
    monkeypatch.setattr(cli_module, "_get_store", lambda data_dir=None: failing_store)

    runner = CliRunner()
    result = runner.invoke(cli_module.cli, [
        "discuss", "topic", "--persist-only", "--synthesis", "s",
        "--roles", "SystemArchitect", "--quiet", "--data-dir", str(tmp_path / "data"),
    ])
    assert result.exit_code == 1, result.output
    assert "persist_save_error" in result.stderr
    assert "FORGE_COUNCIL_DONE=persisted" not in result.stderr
    # L1 must not be recorded for a session that was never persisted.
    assert memory.count_sessions() == 0


def test_persist_only_save_success_keeps_marker(tmp_path, monkeypatch) -> None:
    """A healthy persist-only save keeps the persisted marker and records L1."""
    from unittest.mock import MagicMock

    from forge_council.engine import CouncilEngine
    from forge_council.memory import RoleMemory

    memory = RoleMemory(db_path=tmp_path / "growth.db")
    engine = CouncilEngine(memory=memory)
    engine.client = MagicMock()
    monkeypatch.setattr(cli_module, "_make_engine", lambda data_dir=None: (engine, memory))

    # member-responses give _record_experiences a fake round to work from
    from forge_council.store import DiscussionStore
    store = DiscussionStore(db_path=tmp_path / "data" / "forge_council.db")
    monkeypatch.setattr(cli_module, "_get_store", lambda data_dir=None: store)

    runner = CliRunner()
    result = runner.invoke(cli_module.cli, [
        "discuss", "topic", "--persist-only", "--synthesis", "s",
        "--roles", "SystemArchitect", "--quiet",
        "--member-responses", '{"SystemArchitect": "approve the plan"}',
        "--data-dir", str(tmp_path / "data"),
    ])
    assert result.exit_code == 0, result.output
    assert "FORGE_COUNCIL_DONE=persisted" in result.stderr
    assert memory.count_sessions() == 1  # L1 recorded via the fake round


def test_discuss_save_failure_is_loud_and_cleans_orphans(tmp_path, monkeypatch) -> None:
    """A normal discussion whose store save fails must surface FORGE_COUNCIL_SAVE=failed,
    skip L2/L3, and remove the orphaned L1 experiences so growth counts stay honest."""
    from unittest.mock import MagicMock

    from forge_council.engine import CouncilEngine
    from forge_council.memory import RoleMemory
    from forge_council.models import AgentRole, DiscussionRound, Experience

    memory = RoleMemory(db_path=tmp_path / "growth.db")
    engine = CouncilEngine(memory=memory)
    engine.client = MagicMock()
    # A "completed" session, as if the discussion ran and L1 already recorded.
    session = engine.build_session("t", [AgentRole.ARCHITECT])
    session.rounds = [DiscussionRound(round_number=1, responses={}, errors={})]
    session.synthesis = "done"
    memory.record(Experience(role=AgentRole.ARCHITECT, topic="t", position="p",
                             session_id=session.id))
    assert memory.count_sessions() == 1

    monkeypatch.setattr(cli_module, "_make_engine", lambda data_dir=None: (engine, memory))
    monkeypatch.setattr(cli_module, "_run_discuss_with_progress",
                        lambda *a, **k: (session, True))
    failing_store = MagicMock()
    failing_store.save.side_effect = OSError("disk full")
    monkeypatch.setattr(cli_module, "_get_store", lambda data_dir=None: failing_store)

    runner = CliRunner()
    result = runner.invoke(cli_module.cli, [
        "discuss", "topic", "--roles", "SystemArchitect", "--rounds", "1",
        "--no-health-check", "--quiet", "--data-dir", str(tmp_path / "data"),
    ])
    # The discussion itself succeeded (exit 0 + success marker) but persistence
    # is reported loudly via a dedicated marker.
    assert result.exit_code == 0, result.output
    assert "FORGE_COUNCIL_SAVE=failed" in result.stderr
    # Orphaned L1 experiences removed so growth counts don't inflate.
    assert memory.count_sessions() == 0


# ─── Progress display (Rich Live) regression guards ──────────────────────────

def test_progress_display_renders_all_phases() -> None:
    """ProgressDisplay._render() must render every phase without error.

    This used to crash twice: ``len(self.session_rounds)`` was called on an int
    counter (TypeError during member_call), and ``Text.assemble`` was fed
    ``Text``/``Spinner`` renderables instead of ``(text, style)`` tuples.  The
    display only ever ran in a real TTY, so piped CI never caught it.
    """
    from forge_council.cli import ProgressDisplay

    pd = ProgressDisplay("topic", [AgentRole.DEVELOPER], 3)
    for phase in ("starting", "member_call", "synthesizing", "done"):
        pd._phase = phase
        panel = pd._render()
        assert panel is not None, phase
    # member_call path exercises the round counter + spinner composition.
    pd("member_call", "SoftwareDeveloper")
    pd.session_rounds = 1
    assert pd._render() is not None


def test_live_spinner_accepts_callable_renderable() -> None:
    """Live must take the progress renderer as a callable (get_renderable=).

    Rich 14.3.3+ no longer auto-calls callables passed as the positional
    ``renderable`` arg, so ``Live(pd._render, ...)`` crashes a real TTY with
    ``NotRenderableError: Unable to render <bound method ProgressDisplay._render>``.
    A forced-terminal console reproduces the interactive path the smoke tests
    (piped stdout) never exercise.
    """
    from rich.console import Console
    from rich.live import Live

    from forge_council.cli import ProgressDisplay

    pd = ProgressDisplay("topic", [AgentRole.DEVELOPER], 3)
    rec = Console(force_terminal=True, record=True)
    with Live(get_renderable=pd._render, console=rec, refresh_per_second=20, transient=True):
        pd("member_call", "SoftwareDeveloper")
        pd.session_rounds = 1
        pd("synthesizing", "")
        pd("done", "")
    text = rec.export_text()
    assert "Round" in text or "ForgeCouncil" in text
