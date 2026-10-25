"""Tests for centralized data directory resolution (data_dir.py)."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from forge_council import data_dir as data_dir_module
from forge_council.data_dir import (
    DEFAULT_DATA_ROOT,
    GROWTH_DATA_ROOT,
    _sanitize_name,
    detect_project_name,
    detect_project_name_at,
    resolve_data_dir,
    resolve_db_path,
    resolve_growth_db_path,
)
from forge_council.memory import RoleMemory
from forge_council.models import DiscussionSession
from forge_council.store import DiscussionStore


class TestSanitizeName:
    def test_simple_name(self):
        assert _sanitize_name("MyProject") == "myproject"

    def test_special_chars(self):
        assert _sanitize_name("My Project (v2)") == "my-project-v2"

    def test_consecutive_hyphens(self):
        assert _sanitize_name("a---b") == "a-b"

    def test_leading_trailing_hyphens(self):
        assert _sanitize_name("-my-project-") == "my-project"

    def test_empty_string(self):
        assert _sanitize_name("") == "default"

    def test_only_special_chars(self):
        assert _sanitize_name("!@#$%") == "default"

    def test_dots_preserved(self):
        assert _sanitize_name("my.project") == "my.project"

    def test_underscores_preserved(self):
        assert _sanitize_name("my_project") == "my_project"


class TestDetectProjectName:
    def test_env_var_override(self):
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": "custom-project"}):
            assert detect_project_name() == "custom-project"

    def test_git_remote_fallback(self, tmp_path):
        """When FORGE_COUNCIL_PROJECT is not set, try git remote."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": ""}, clear=False):
            with patch("forge_council.data_dir.subprocess.run") as mock_run:
                from subprocess import CompletedProcess
                mock_run.return_value = CompletedProcess(
                    args=[], returncode=0,
                    stdout="https://github.com/user/my-repo.git\n",
                )
                assert detect_project_name() == "my-repo"

    def test_cwd_fallback(self, tmp_path):
        """When no env var and no git remote, use CWD basename."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": ""}, clear=False):
            with patch("forge_council.data_dir.subprocess.run") as mock_run:
                from subprocess import CompletedProcess
                mock_run.return_value = CompletedProcess(
                    args=[], returncode=1, stdout=""
                )
                with patch("forge_council.data_dir.Path.cwd", return_value=Path("/home/user/MyCoolProject")):
                    assert detect_project_name() == "mycoolproject"

    def test_git_remote_ssh_format(self):
        """git@github.com:user/repo.git → repo"""
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": ""}, clear=False):
            with patch("forge_council.data_dir.subprocess.run") as mock_run:
                from subprocess import CompletedProcess
                mock_run.return_value = CompletedProcess(
                    args=[], returncode=0,
                    stdout="git@github.com:user/quant-strategy.git\n",
                )
                assert detect_project_name() == "quant-strategy"


class TestDetectProjectNameAt:
    """Detect a reviewed project's identity without trusting the caller's CWD."""

    def test_uses_git_origin_of_given_path(self, tmp_path):
        from subprocess import CompletedProcess

        with patch("forge_council.data_dir.subprocess.run") as mock_run:
            mock_run.return_value = CompletedProcess(
                args=[], returncode=0,
                stdout="https://github.com/user/cc-connect.git\n",
            )
            assert detect_project_name_at(tmp_path) == "cc-connect"
            assert mock_run.call_args.kwargs["cwd"] == str(tmp_path)

    def test_falls_back_to_directory_name(self, tmp_path):
        from subprocess import CompletedProcess

        target = tmp_path / "Some Project"
        target.mkdir()
        with patch("forge_council.data_dir.subprocess.run") as mock_run:
            mock_run.return_value = CompletedProcess(args=[], returncode=1, stdout="")
            assert detect_project_name_at(target) == "some-project"


class TestResolveDataDir:
    def test_explicit_data_dir(self, tmp_path):
        """Explicit --data-dir takes absolute precedence."""
        custom = tmp_path / "my-data"
        result = resolve_data_dir(data_dir=str(custom))
        assert result == custom
        assert result.exists()

    def test_env_var_data_dir(self, tmp_path):
        """FORGE_COUNCIL_DATA_DIR env var is used when no explicit --data-dir."""
        custom = tmp_path / "env-data"
        with patch.dict(os.environ, {"FORGE_COUNCIL_DATA_DIR": str(custom)}):
            result = resolve_data_dir(data_dir=None)
            assert result == custom
            assert result.exists()

    def test_auto_detected_project(self):
        """When no explicit dir or env var, auto-detect from project name."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_DATA_DIR": ""}, clear=False):
            with patch("forge_council.data_dir.detect_project_name", return_value="test-project"):
                result = resolve_data_dir(data_dir=None)
                assert result == data_dir_module.DEFAULT_DATA_ROOT / "test-project"
                assert result.exists()

    def test_relative_data_dir_resolved_against_cwd(self, tmp_path, caplog):
        """Relative --data-dir is resolved against CWD, with a deprecation warning.

        A relative --data-dir is the legacy anti-pattern: it creates a folder
        inside the consuming project (e.g. ``--data-dir .forge-council`` →
        ``<project>/.forge-council``), defeating the centralized layout.  It
        must keep working for backward compat, but warn loudly so callers
        migrate to ``--project <name>``.
        """
        import logging
        with caplog.at_level(logging.WARNING, logger="forge_council.data_dir"):
            with patch("forge_council.data_dir.Path.cwd", return_value=tmp_path):
                result = resolve_data_dir(data_dir="relative-dir")
        assert result == tmp_path / "relative-dir"
        assert result.exists()
        assert any("Relative --data-dir" in r.message for r in caplog.records)
        assert any("FORGE_COUNCIL_PROJECT" in r.message for r in caplog.records)

    def test_absolute_data_dir_does_not_warn(self, tmp_path, caplog):
        """Absolute --data-dir (custom location / test tmp dir) stays quiet."""
        import logging
        with caplog.at_level(logging.WARNING, logger="forge_council.data_dir"):
            result = resolve_data_dir(data_dir=str(tmp_path / "custom"))
        assert result == tmp_path / "custom"
        assert caplog.records == []

    def test_explicit_project_name(self):
        """Explicit project_name parameter overrides auto-detection."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_DATA_DIR": ""}, clear=False):
            result = resolve_data_dir(data_dir=None, project_name="explicit-name")
            assert result == data_dir_module.DEFAULT_DATA_ROOT / "explicit-name"


class TestResolveDbPath:
    def test_default_db_path(self):
        """Default DB path is <data_dir>/forge_council.db."""
        with patch.dict(os.environ, {"FORGE_COUNCIL_DATA_DIR": ""}, clear=False):
            with patch("forge_council.data_dir.detect_project_name", return_value="test-proj"):
                db_path = resolve_db_path(data_dir=None)
                assert db_path.name == "forge_council.db"
                assert db_path.parent == data_dir_module.DEFAULT_DATA_ROOT / "test-proj"

    def test_custom_db_filename(self, tmp_path):
        """Custom db_filename parameter."""
        custom = tmp_path / "my-data"
        db_path = resolve_db_path(data_dir=str(custom), db_filename="custom.db")
        assert db_path.name == "custom.db"
        assert db_path.parent == custom

    def test_explicit_data_dir(self, tmp_path):
        """Explicit data_dir produces correct db path."""
        custom = tmp_path / "explicit"
        db_path = resolve_db_path(data_dir=str(custom))
        assert db_path == custom / "forge_council.db"


class TestStoreDefaultPath:
    """Verify DiscussionStore and RoleMemory use centralized path by default."""

    def test_store_uses_resolve_db_path(self):
        """DiscussionStore() with no args uses resolve_db_path()."""
        with patch("forge_council.data_dir.detect_project_name", return_value="test-store"):
            store = DiscussionStore()
            assert "test-store" in str(store.db_path)
            assert store.db_path.name == "forge_council.db"

    def test_memory_uses_growth_db_path(self):
        """RoleMemory() with no args uses resolve_growth_db_path() (shared cross-project DB)."""
        memory = RoleMemory()
        assert memory.db_path == resolve_growth_db_path()
        assert "growth" in str(memory.db_path)
        assert memory.db_path.name == "experiences.db"

    def test_explicit_db_path_still_works(self, tmp_path):
        """Explicit db_path parameter is not affected by the refactor."""
        db = tmp_path / "custom.db"
        store = DiscussionStore(db_path=db)
        assert store.db_path == db

        memory = RoleMemory(db_path=tmp_path / "mem.db")
        assert memory.db_path == tmp_path / "mem.db"


class TestCrossProjectIsolation:
    """Verify different projects get separate databases."""

    def test_different_projects_separate_dbs(self, tmp_path):
        """Two project names produce two separate database files."""

        db_a = tmp_path / "project-a" / "forge_council.db"
        db_b = tmp_path / "project-b" / "forge_council.db"

        store_a = DiscussionStore(db_path=db_a)
        store_b = DiscussionStore(db_path=db_b)

        # Create sessions with distinct topics
        session_a = DiscussionSession(topic="Project A topic", members=[], mode="standard")
        session_b = DiscussionSession(topic="Project B topic", members=[], mode="standard")

        store_a.save(session_a)
        store_b.save(session_b)

        # Verify isolation
        recent_a = store_a.list_recent(limit=10)
        recent_b = store_b.list_recent(limit=10)
        assert len(recent_a) == 1
        assert len(recent_b) == 1
        assert recent_a[0]["topic"] == "Project A topic"
        assert recent_b[0]["topic"] == "Project B topic"


class TestOriginDetection:
    """The project origin is the git repo root, not the CWD leaf."""

    def test_git_repo_root_returns_toplevel(self, tmp_path):
        from subprocess import CompletedProcess
        with patch("forge_council.data_dir.subprocess.run") as mock_run:
            mock_run.return_value = CompletedProcess(
                args=[], returncode=0, stdout=str(tmp_path) + "\n",
            )
            assert data_dir_module._git_repo_root() == tmp_path

    def test_git_repo_root_none_when_not_a_repo(self):
        from subprocess import CompletedProcess
        with patch("forge_council.data_dir.subprocess.run") as mock_run:
            mock_run.return_value = CompletedProcess(args=[], returncode=128, stdout="")
            assert data_dir_module._git_repo_root() is None

    def test_detect_project_name_prefers_git_root_over_deep_cwd(self, tmp_path):
        """Deep subdirectory must not mis-detect as a project (design review M4)."""
        from subprocess import CompletedProcess
        repo_root = tmp_path / "big-repo"
        deep_dir = repo_root / "src" / "module"
        deep_dir.mkdir(parents=True)

        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": ""}, clear=False):
            with patch("forge_council.data_dir.subprocess.run") as mock_run:
                # 1st call: git remote get-url → not available
                # 2nd call: git rev-parse --show-toplevel → repo root
                mock_run.side_effect = [
                    CompletedProcess(args=[], returncode=1, stdout=""),
                    CompletedProcess(args=[], returncode=0, stdout=str(repo_root) + "\n"),
                ]
                with patch("forge_council.data_dir.Path.cwd", return_value=deep_dir):
                    assert detect_project_name() == "big-repo"

    def test_fingerprint_is_stable_and_discriminating(self, tmp_path):
        """Same origin → same fingerprint; different origins → different."""
        a = tmp_path / "x" / "backend"
        b = tmp_path / "y" / "backend"
        a.mkdir(parents=True)
        b.mkdir(parents=True)
        fa = data_dir_module._compute_fingerprint(a)
        assert fa == data_dir_module._compute_fingerprint(a)
        assert fa != data_dir_module._compute_fingerprint(b)


class TestCollisionDetection:
    """Two different projects with the same name must not share data."""

    def _setup(self, monkeypatch, tmp_path, name="backend"):
        root = tmp_path / "data-root"
        monkeypatch.setattr(data_dir_module, "DEFAULT_DATA_ROOT", root)
        origin_a = tmp_path / "proj-a" / name
        origin_b = tmp_path / "proj-b" / name
        origin_a.mkdir(parents=True)
        origin_b.mkdir(parents=True)
        monkeypatch.setattr(data_dir_module, "detect_project_name", lambda: name)
        return origin_a, origin_b

    def test_second_project_with_same_name_isolated_to_hash_dir(self, tmp_path, monkeypatch):
        origin_a, origin_b = self._setup(monkeypatch, tmp_path)
        fp_a = data_dir_module._compute_fingerprint(origin_a)
        fp_b = data_dir_module._compute_fingerprint(origin_b)
        assert fp_a != fp_b

        # First project claims the bare name.
        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: origin_a)
        pa = resolve_data_dir()
        assert pa == data_dir_module.DEFAULT_DATA_ROOT / "backend"

        # Second project with the same inferred name collides → hash dir.
        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: origin_b)
        pb = resolve_data_dir()
        assert pb == data_dir_module.DEFAULT_DATA_ROOT / f"backend-{fp_b}"
        assert pb.exists()
        marker_text = (pb / ".project-marker").read_text(encoding="utf-8")
        assert "redirected_from=backend" in marker_text

        # Deterministic: resolving project A again returns its original dir.
        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: origin_a)
        assert resolve_data_dir() == pa

    def test_marker_fingerprint_backfilled_without_redirect(self, tmp_path, monkeypatch):
        """Pre-fingerprint markers (old format) get backfilled in place."""
        root = tmp_path / "data-root"
        monkeypatch.setattr(data_dir_module, "DEFAULT_DATA_ROOT", root)
        origin = tmp_path / "repo"
        origin.mkdir(parents=True)
        proj_dir = root / "myproj"
        proj_dir.mkdir(parents=True)
        (proj_dir / ".project-marker").write_text(
            "project=myproj\ncreated=2026-01-01\nhost=h\n", encoding="utf-8",
        )
        monkeypatch.setattr(data_dir_module, "detect_project_name", lambda: "myproj")
        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: origin)

        path = resolve_data_dir()
        assert path == proj_dir  # same origin, no redirect
        fp = data_dir_module._compute_fingerprint(origin)
        assert f"fingerprint={fp}" in (proj_dir / ".project-marker").read_text(encoding="utf-8")

    def test_legacy_fingerprint_no_origin_rekeys_without_redirect(self, tmp_path, monkeypatch):
        """A marker with an OLD path-scheme fingerprint but no origin line must be
        re-keyed to the stable-origin fingerprint WITHOUT redirecting.

        This is the BalloonStamp scenario: ``balloonstamp/`` carried the legacy
        path-based fingerprint (72868b1f); the new remote-based fingerprint differs
        (ca7734f9). With no origin recorded, we cannot prove a collision, so the
        data must stay in the bare directory — otherwise a scheme change fragments
        every existing project into ``<name>-<hash>`` dirs.
        """
        root = tmp_path / "data-root"
        monkeypatch.setattr(data_dir_module, "DEFAULT_DATA_ROOT", root)
        origin = tmp_path / "repo"
        origin.mkdir(parents=True)
        proj_dir = root / "balloonstamp"
        proj_dir.mkdir(parents=True)
        # Legacy marker: fingerprint present (old path scheme), NO origin line.
        legacy_fp = "72868b1f"
        (proj_dir / ".project-marker").write_text(
            f"project=balloonstamp\ncreated=2026-07-30\nhost=h\nfingerprint={legacy_fp}\n",
            encoding="utf-8",
        )
        monkeypatch.setattr(data_dir_module, "detect_project_name", lambda: "balloonstamp")
        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: origin)

        path = resolve_data_dir()
        # Must stay in the bare dir — no redirect despite differing fingerprints.
        assert path == proj_dir
        marker = (proj_dir / ".project-marker").read_text(encoding="utf-8")
        new_fp = data_dir_module._compute_fingerprint(origin)
        assert new_fp != legacy_fp  # sanity: the two schemes genuinely differ
        assert f"fingerprint={new_fp}" in marker  # re-keyed in place
        assert f"origin={origin}" in marker  # stable origin backfilled

    def test_explicit_project_name_never_redirects(self, tmp_path, monkeypatch):
        """Deliberate naming (project_name / env var) wins over collision checks."""
        root = tmp_path / "data-root"
        monkeypatch.setattr(data_dir_module, "DEFAULT_DATA_ROOT", root)
        origin_a = tmp_path / "a"
        origin_b = tmp_path / "b"
        origin_a.mkdir(parents=True)
        origin_b.mkdir(parents=True)

        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: origin_a)
        p1 = resolve_data_dir(project_name="shared")
        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: origin_b)
        p2 = resolve_data_dir(project_name="shared")
        assert p1 == p2 == root / "shared"

    def test_env_project_explicit_never_redirects(self, tmp_path, monkeypatch):
        root = tmp_path / "data-root"
        monkeypatch.setattr(data_dir_module, "DEFAULT_DATA_ROOT", root)
        monkeypatch.setattr(data_dir_module, "detect_project_name", lambda: "envproj")
        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: tmp_path / "a")
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": "envproj", "FORGE_COUNCIL_DATA_DIR": ""}):
            p1 = resolve_data_dir()
        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: tmp_path / "b")
        with patch.dict(os.environ, {"FORGE_COUNCIL_PROJECT": "envproj", "FORGE_COUNCIL_DATA_DIR": ""}):
            p2 = resolve_data_dir()
        assert p1 == p2 == root / "envproj"


class TestProjectIdentity:
    def test_project_identity_shape(self, tmp_path, monkeypatch):
        root = tmp_path / "data-root"
        monkeypatch.setattr(data_dir_module, "DEFAULT_DATA_ROOT", root)
        origin = tmp_path / "repo"
        origin.mkdir(parents=True)
        monkeypatch.setattr(data_dir_module, "detect_project_name", lambda: "ident")
        monkeypatch.setattr(data_dir_module, "_canonical_origin", lambda: origin)

        info = data_dir_module.project_identity()
        assert info["name"] == "ident"
        assert info["fingerprint"] == data_dir_module._compute_fingerprint(origin)
        assert info["data_dir"] == str(root / "ident")
        assert info["collision_detected"] == "false"
