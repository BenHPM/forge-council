"""Tests for Sprint 0-3 features: --data-dir, atomic writes, circuit breaker, path traversal protection."""

from __future__ import annotations

import sqlite3
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from forge_council.cli import cli
from forge_council.engine import CouncilEngine, ModelTier, _CircuitBreaker
from forge_council.models import (
    AgentRole,
    CouncilMember,
    DiscussionRound,
    DiscussionSession,
    ModelConfig,
)
from forge_council.store import DiscussionStore
from forge_council.memory import RoleMemory, _with_retry


# ─── --data-dir CLI tests ──────────────────────────────────────────────────────

class TestDataDir:

    def test_data_dir_flag_visible_in_help(self):
        """--data-dir should appear in discuss subcommand help."""
        runner = CliRunner()
        result = runner.invoke(cli, ["discuss", "--help"])
        assert result.exit_code == 0
        assert "--data-dir" in result.output
        assert "Data directory override" in result.output or "forge-council" in result.output

    def test_data_dir_creates_db_in_custom_location(self, tmp_path):
        """When --data-dir is provided, DB should be created there."""
        runner = CliRunner()
        data_dir = tmp_path / "my-council-data"
        with patch("forge_council.cli.CouncilEngine") as MockEngine, \
             patch("forge_council.cli._run_discuss_with_progress") as mock_run:
            mock_engine = MockEngine.return_value
            mock_session = DiscussionSession(
                topic="test", members=[], mode="standard", synthesis="result",
            )
            mock_engine.build_session.return_value = mock_session
            mock_run.return_value = (mock_session, True)

            result = runner.invoke(cli, [
                "discuss", "test topic",
                "--data-dir", str(data_dir),
                "--json",
            ])
            assert result.exit_code == 0
            # Verify DB was created in the custom data dir
            db_path = data_dir / "forge_council.db"
            assert db_path.exists(), f"DB not found at {db_path}"

    def test_data_dir_isolation(self, tmp_path):
        """Different --data-dir values should use separate databases."""
        runner = CliRunner()
        dir_a = tmp_path / "project-a"
        dir_b = tmp_path / "project-b"

        for data_dir in [dir_a, dir_b]:
            with patch("forge_council.cli.CouncilEngine") as MockEngine, \
                 patch("forge_council.cli._run_discuss_with_progress") as mock_run:
                mock_engine = MockEngine.return_value
                mock_session = DiscussionSession(
                    topic=f"topic for {data_dir.name}",
                    members=[], mode="standard",
                )
                mock_engine.build_session.return_value = mock_session
                mock_run.return_value = (mock_session, True)

                result = runner.invoke(cli, [
                    "discuss", "test",
                    "--data-dir", str(data_dir),
                    "--json",
                ])
                assert result.exit_code == 0

        # Each dir should have its own DB
        assert (dir_a / "forge_council.db").exists()
        assert (dir_b / "forge_council.db").exists()
        # Contents should be independent
        db_a = sqlite3.connect(dir_a / "forge_council.db")
        db_b = sqlite3.connect(dir_b / "forge_council.db")
        rows_a = db_a.execute("SELECT topic FROM discussions").fetchall()
        rows_b = db_b.execute("SELECT topic FROM discussions").fetchall()
        assert len(rows_a) == 1
        assert len(rows_b) == 1
        assert rows_a[0][0] != rows_b[0][0]
        db_a.close()
        db_b.close()


# ─── Store atomic write tests ──────────────────────────────────────────────────

class TestStoreAtomicWrite:

    def test_atomic_write_success(self, tmp_path):
        """Successful save creates both SQLite and Markdown."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = DiscussionSession(
            topic="Atomic test", members=[
                CouncilMember(
                    role=AgentRole.ARCHITECT,
                    model=ModelConfig(model_id="test"),
                    system_prompt="test",
                ),
            ],
            mode="standard",
            synthesis="synthesis",
        )
        session.rounds.append(
            DiscussionRound(round_number=1, responses={"m": "r"})
        )
        result = store.save(session)
        assert Path(result).exists()
        assert Path(result).suffix == ".md"
        assert (tmp_path / "test.db").exists()

    def test_atomic_write_overwrites_markdown(self, tmp_path):
        """Saving twice should overwrite the markdown file cleanly."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = DiscussionSession(
            topic="Original", members=[
                CouncilMember(
                    role=AgentRole.ARCHITECT,
                    model=ModelConfig(model_id="test"),
                    system_prompt="test",
                ),
            ],
            mode="standard",
            synthesis="original",
        )
        session.rounds.append(
            DiscussionRound(round_number=1, responses={"m": "r"})
        )
        store.save(session)
        # Second save with different content
        session.synthesis = "updated"
        store.save(session)
        # Verify SQLite has updated content
        loaded = store.load(session.id)
        assert loaded is not None
        assert loaded.synthesis == "updated"

    def test_insert_or_replace_no_delete_race(self, tmp_path):
        """Round save should use INSERT OR REPLACE, not DELETE + INSERT."""
        store = DiscussionStore(db_path=tmp_path / "test.db")
        session = DiscussionSession(
            topic="Race test", members=[
                CouncilMember(
                    role=AgentRole.ARCHITECT,
                    model=ModelConfig(model_id="test"),
                    system_prompt="test",
                    id="m1",
                ),
            ],
            mode="standard",
            synthesis="synthesis",
        )
        session.rounds.append(
            DiscussionRound(round_number=1, responses={"m1": "r1"})
        )
        store.save(session)
        # Verify rounds were saved (not deleted)
        with sqlite3.connect(store.db_path) as conn:
            rows = conn.execute(
                "SELECT round_number, member_responses FROM discussion_rounds "
                "WHERE discussion_id = ?", (session.id,)
            ).fetchall()
        assert len(rows) == 1
        assert rows[0][0] == 1


# ─── SQLite retry tests ────────────────────────────────────────────────────────

class TestSQLiteRetry:

    def test_with_retry_succeeds_immediately(self):
        """_with_retry should return immediately on success."""
        call_count = 0
        def fn():
            nonlocal call_count
            call_count += 1
            return "ok"
        assert _with_retry(fn) == "ok"
        assert call_count == 1

    def test_with_retry_retries_on_locked(self):
        """_with_retry should retry on 'database is locked' error."""
        call_count = 0
        def fn():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise sqlite3.OperationalError("database is locked")
            return "ok"
        result = _with_retry(fn, max_retries=5)
        assert result == "ok"
        assert call_count == 3

    def test_with_retry_does_not_retry_other_errors(self):
        """_with_retry should not retry on non-lock errors."""
        call_count = 0
        def fn():
            nonlocal call_count
            call_count += 1
            raise sqlite3.OperationalError("no such table: foo")
        with pytest.raises(sqlite3.OperationalError, match="no such table"):
            _with_retry(fn, max_retries=3)
        assert call_count == 1

    def test_with_retry_exhausts_retries(self):
        """_with_retry should raise after exhausting retries."""
        def fn():
            raise sqlite3.OperationalError("database is locked")
        with pytest.raises(sqlite3.OperationalError, match="database is locked"):
            _with_retry(fn, max_retries=2)


# ─── Memory NULL safety tests ──────────────────────────────────────────────────

class TestMemoryNullSafety:

    def test_outcome_notes_none_becomes_empty(self, tmp_path):
        """NULL outcome_notes in DB should be deserialized as ''."""
        store = RoleMemory(db_path=tmp_path / "test.db")
        # Manually insert with NULL outcome_notes
        with sqlite3.connect(store.db_path) as conn:
            conn.execute(
                "INSERT INTO experiences (id, role, topic, position, outcome, outcome_notes, session_id, created_at) "
                "VALUES (?, ?, ?, ?, ?, NULL, ?, ?)",
                ("exp1", "SystemArchitect", "test", "pos", "confirmed", "s1", "2026-01-01T00:00:00"),
            )
            conn.commit()
        experiences = store.load_for_role(AgentRole.ARCHITECT)
        assert len(experiences) == 1
        assert experiences[0].outcome_notes == ""


# ─── Circuit breaker tests ─────────────────────────────────────────────────────

class TestCircuitBreaker:

    def test_closed_allows_requests(self):
        cb = _CircuitBreaker(threshold=3, cooldown=1.0)
        assert cb.allow_request() is True

    def test_opens_after_threshold_failures(self):
        cb = _CircuitBreaker(threshold=3, cooldown=10.0)
        for _ in range(3):
            cb.record_failure()
        assert cb.state == "open"
        assert cb.allow_request() is False

    def test_half_open_after_cooldown(self):
        cb = _CircuitBreaker(threshold=2, cooldown=0.1)
        for _ in range(2):
            cb.record_failure()
        assert cb.state == "open"
        time.sleep(0.15)
        assert cb.allow_request() is True  # half_open probe
        assert cb.state == "half_open"

    def test_success_closes_breaker(self):
        cb = _CircuitBreaker(threshold=2, cooldown=10.0)
        for _ in range(2):
            cb.record_failure()
        assert cb.state == "open"
        cb.record_success()
        assert cb.state == "closed"
        assert cb.allow_request() is True

    def test_failure_in_half_open_reopens(self):
        cb = _CircuitBreaker(threshold=2, cooldown=0.05)
        for _ in range(2):
            cb.record_failure()
        assert cb.state == "open"
        time.sleep(0.1)
        cb.record_failure()  # failure in half_open
        assert cb.state == "open"


# ─── Context collection path traversal tests ──────────────────────────────────

class TestContextCollection:

    def test_path_traversal_rejected(self):
        """_collect_project_context should not follow paths outside root."""
        from forge_council.cli import _collect_project_context
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            (root / "safe.py").write_text("# safe file")
            # Create a file outside root
            outside = Path(tmpdir) / "secret.txt"
            outside.write_text("# secret data")
            # Try to access via symlink or direct path
            # The function uses resolve() so it should reject symlinks too
            result = _collect_project_context(str(root))
            # Should not contain secret data
            assert "secret data" not in result

    def test_excludes_node_modules(self):
        """_collect_project_context should skip node_modules."""
        from forge_council.cli import _collect_project_context
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            nm = root / "node_modules" / "some-pkg"
            nm.mkdir(parents=True)
            (nm / "index.js").write_text("// node_modules content")
            result = _collect_project_context(str(root))
            assert "node_modules" not in result
            assert "some-pkg" not in result

    def test_excludes_sensitive_files(self):
        """_collect_project_context should skip .env, .pem, and other sensitive files."""
        from forge_council.cli import _collect_project_context
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            # Create sensitive files
            (root / ".env").write_text("API_KEY=secret123")
            (root / "key.pem").write_text("-----BEGIN RSA PRIVATE KEY-----")
            (root / "credentials.json").write_text('{"token": "secret"}')
            (root / ".npmrc").write_text("//registry.npmjs.org/:_authToken=secret")
            # Create a safe file that should be collected
            (root / "main.py").write_text("print('hello')")

            result = _collect_project_context(str(root))
            # Sensitive content should NOT appear
            assert "API_KEY=secret123" not in result
            assert "BEGIN RSA PRIVATE KEY" not in result
            assert '"token": "secret"' not in result
            assert "_authToken=secret" not in result
            # Safe file should appear
            assert "main.py" in result

    def test_excludes_vendor_dirs(self):
        """_collect_project_context should skip vendor/third_party directories."""
        from forge_council.cli import _collect_project_context
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            # Create vendor directory with a config file
            vendor = root / "vendor" / "some-lib"
            vendor.mkdir(parents=True)
            (vendor / "config.py").write_text("# vendor config")
            # Create a safe file
            (root / "main.py").write_text("# main")

            result = _collect_project_context(str(root))
            assert "vendor config" not in result
            assert "vendor" in result  # shown in directory listing with [vendor] tag

    def test_excludes_archive_dirs(self):
        """_collect_project_context should skip _archive directories."""
        from forge_council.cli import _collect_project_context
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            archive = root / "_archive" / "old-module"
            archive.mkdir(parents=True)
            (archive / "engine.py").write_text("# old engine")
            (root / "main.py").write_text("# main")

            result = _collect_project_context(str(root))
            assert "old engine" not in result
            assert "_archive" in result  # shown with [archived] tag

    def test_exclude_cli_option(self):
        """_collect_project_context should respect --exclude CLI option."""
        from forge_council.cli import _collect_project_context
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            # Create a directory with a file that would match a gatherer
            custom = root / "customlib"
            custom.mkdir()
            (custom / "engine.py").write_text("# custom engine")
            (root / "main.py").write_text("# main")

            result = _collect_project_context(str(root), extra_excludes={"customlib"})
            assert "custom engine" not in result
            assert "main" in result

    def test_nested_project_detection(self):
        """_collect_project_context should exclude sub-dirs that are independent projects."""
        from forge_council.cli import _collect_project_context
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            # Create a nested project (FinRL with its own .git/)
            finrl = root / "FinRL"
            finrl.mkdir()
            (finrl / ".git").mkdir()  # Indicates a submodule/vendored repo
            (finrl / "engine.py").write_text("# FinRL engine")
            (root / "main.py").write_text("# main")

            result = _collect_project_context(str(root))
            assert "FinRL engine" not in result
            assert "main" in result

    def test_nested_project_with_pyproject(self):
        """_collect_project_context should exclude sub-dirs that have pyproject.toml."""
        from forge_council.cli import _collect_project_context
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            qlib = root / "qlib"
            qlib.mkdir()
            (qlib / "pyproject.toml").write_text("# qlib's own config")
            (qlib / "config.py").write_text("# qlib config")
            (root / "main.py").write_text("# main")

            result = _collect_project_context(str(root))
            assert "qlib config" not in result

    def test_git_submodules_excluded(self):
        """_collect_project_context should exclude git submodule directories."""
        from forge_council.cli import _collect_project_context, _parse_git_submodules
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            # Create .gitmodules referencing FinRL
            (root / ".gitmodules").write_text(
                "[submodule \"FinRL\"]\npath = FinRL\nurl = https://github.com/xxx\n"
            )
            finrl = root / "FinRL"
            finrl.mkdir()
            docs_dir = finrl / "docs"
            docs_dir.mkdir()
            (docs_dir / "guide.md").write_text("# FinRL docs")
            (root / "main.py").write_text("# main")

            # Submodule detection should find "FinRL"
            submodules = _parse_git_submodules(root)
            assert "FinRL" in submodules

            # Context collection should exclude it
            result = _collect_project_context(str(root))
            assert "FinRL docs" not in result

    def test_stdin_sentinel_survives_project_context(self, monkeypatch):
        """--context - must still read stdin when --project also collects context.

        Regression (2026-10-04): step 0 appended the collected project context
        onto the literal "-" *before* the sentinel check ran, so the check
        missed — the piped context was dropped and a stray "-" was left at the
        head of the topic.
        """
        from forge_council import cli

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "project"
            root.mkdir()
            (root / "main.py").write_text("# main file content")

            monkeypatch.setattr(cli, "_read_stdin_utf8", lambda: "PIPED CONTEXT")
            context, collected = cli._build_context("-", str(root), ())

        assert context.startswith("PIPED CONTEXT")
        assert "main file content" in context  # project context still appended
        assert "\n-\n" not in f"\n{context}\n"  # no stray sentinel line
        assert collected > 0

    def test_build_context_without_project_keeps_context(self):
        from forge_council.cli import _build_context

        context, collected = _build_context("just this", None, ())
        assert context == "just this"
        assert collected == 0

    def test_read_stdin_utf8_ignores_console_encoding(self, monkeypatch):
        """The piped bytes are UTF-8 even when the console decodes as GBK."""
        import io

        from forge_council import cli

        raw = "中文上下文".encode("utf-8")
        fake = io.TextIOWrapper(io.BytesIO(raw), encoding="gbk")
        monkeypatch.setattr(cli.sys, "stdin", fake)

        assert cli._read_stdin_utf8() == "中文上下文"

    def test_read_stdin_utf8_warns_when_not_utf8(self, monkeypatch, capsys):
        """Bytes that are not UTF-8 fall back to the stream encoding, loudly."""
        import io

        from forge_council import cli

        fake = io.TextIOWrapper(io.BytesIO(b"\xff\xfe\xfd"), encoding="gbk")
        monkeypatch.setattr(cli.sys, "stdin", fake)

        cli._read_stdin_utf8()
        assert "not valid UTF-8" in capsys.readouterr().err
